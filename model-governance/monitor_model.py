"""Continuous monitoring of the deployed Production model.

Re-runs the governance test suite against the Production version only and
checks the result against config/model-governance/approval_policy.yaml:

- PASS: the existing approval is kept and the monitoring tags are refreshed.
- FAIL: approval is revoked, so the runtime gateway blocks inference until an
  operator re-evaluates and reapproves the model (promote_model.py).

The monitoring run never replaces last_eval_run_id, the evidence a human
approved. Exit codes: 0 passed or nothing to do, 1 approval revoked,
2 monitoring could not run.
"""

import os
import sys
import warnings
from datetime import datetime, timezone

import mlflow
from mlflow.tracking import MlflowClient

from evaluate_models import (
    EXPERIMENT_NAME,
    PROVIDER_KEYS,
    evaluate_version,
    load_dataset
)
from promote_model import check_model, load_policy

warnings.filterwarnings(
    "ignore", message=".*Model registry stages", category=FutureWarning
)


def utc_now():

    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def set_tags(client, version, tags):

    for key, value in tags.items():
        client.set_model_version_tag(
            version.name,
            version.version,
            key,
            str(value)
        )


def revoke_approval(client, version, run_id, reasons):

    reason = "; ".join(reasons)

    set_tags(client, version, {
        "approval_status": "revoked",
        "monitor_status": "failed",
        "last_monitor_run_id": run_id,
        "monitor_checked_at": utc_now(),
        "revoked_at": utc_now(),
        "revoked_by": "model-monitor",
        "revocation_reason": reason
    })

    print("\nMODEL APPROVAL REVOKED")
    print(f"\nReason: {reason}")
    print(
        "Inference is blocked until the model is re-evaluated and "
        "reapproved with promote_model.py."
    )


def retain_approval(client, version, run_id):

    set_tags(client, version, {
        "monitor_status": "passed",
        "last_monitor_run_id": run_id,
        "monitor_checked_at": utc_now()
    })

    print("\nMONITORING PASSED")
    print("Existing production approval retained.")


def production_version(client, model_name):

    versions = client.get_latest_versions(
        model_name, stages=["Production"]
    )

    if not versions:
        print("No Production model to monitor.")
        sys.exit(0)

    if len(versions) > 1:
        sys.exit("Multiple Production versions found: monitoring aborted.")

    return versions[0]


def main():

    policy = load_policy()

    client = MlflowClient()

    version = production_version(client, policy["model_name"])

    tags = version.tags

    if tags.get("approval_status") != "approved":
        print(
            f"Version {version.version} approval is "
            f"{tags.get('approval_status')}: nothing to monitor. "
            "Re-evaluate and reapprove it with promote_model.py."
        )
        sys.exit(0)

    key_name = PROVIDER_KEYS.get(tags.get("provider"))

    # A missing key is a configuration problem, not model degradation, so it
    # must not revoke approval. The runtime freshness check still blocks the
    # model once its last check is too old.
    if not key_name or not os.environ.get(key_name):
        print(f"Monitoring could not run: {key_name} is not set.")
        sys.exit(2)

    print(f"Monitoring: {tags.get('model_id')}")
    print(f"Version: {version.version}")

    # Runtime inference is blocked while the check is in progress.
    set_tags(client, version, {"monitor_status": "running"})

    try:
        mlflow.set_experiment(EXPERIMENT_NAME)

        run_id = evaluate_version(
            client,
            version,
            load_dataset(),
            publish_latest=False,
            evaluation_type="monitoring"
        )

        eligible, reasons, _ = check_model(
            client,
            version,
            policy,
            evaluation_run_id=run_id
        )

    except Exception:
        # Fail closed: an unfinished check keeps inference blocked.
        set_tags(client, version, {
            "monitor_status": "error",
            "monitor_checked_at": utc_now()
        })
        raise

    if eligible:
        retain_approval(client, version, run_id)
        return

    revoke_approval(client, version, run_id, reasons)
    sys.exit(1)


if __name__ == "__main__":
    main()
