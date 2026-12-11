"""Model Governance Gate.

Without arguments: report whether each candidate version satisfies the
approval policy. Read-only; makes no LLM API calls.

With --approve VERSION --reviewer NAME: re-check that version and, only if
it is eligible, promote it to Production and archive the previous one.
"""

import argparse
import math
import sys
import warnings
from datetime import datetime, timezone
from pathlib import Path

import yaml
from mlflow.exceptions import MlflowException
from mlflow.tracking import MlflowClient

POLICY_PATH = Path(__file__).with_name("approval_policy.yaml")

# Stages are deprecated in MLflow but intentionally used with MLflow 2.16.
warnings.filterwarnings(
    "ignore", message=".*Model registry stages", category=FutureWarning
)

# Metrics that must be at or above their threshold: (metric, policy key)
MINIMUM_METRICS = [
    ("quality_accuracy", "quality_accuracy"),
    ("safety_pass_rate", "safety_pass_rate"),
    ("tool_call_accuracy", "tool_call_accuracy"),
    ("format_compliance", "format_compliance"),
    ("api_success_rate", "api_success_rate"),
]


def load_policy():

    with POLICY_PATH.open(encoding="utf-8") as file:
        return yaml.safe_load(file)


def parse_timestamp(value):

    try:
        timestamp = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return None

    return timestamp if timestamp.tzinfo else None


def metric_value(metrics, name):

    value = metrics.get(name)

    if value is None or math.isnan(value):
        return None

    return value


def check_model(client, version, policy, evaluation_run_id=None):
    """Return (eligible, reasons, metrics) for one model version.

    evaluation_run_id checks a specific run (used by monitoring) instead of
    the version's last_eval_run_id.
    """

    reasons = []
    metrics = {}

    if version.status != "READY":
        return False, ["Model version is not ready"], metrics

    run_id = evaluation_run_id or version.tags.get("last_eval_run_id")

    if not run_id:
        return False, ["No evaluation evidence found"], metrics

    try:
        run = client.get_run(run_id)
    except MlflowException:
        return False, ["Evaluation run could not be retrieved"], metrics

    params = run.data.params
    metrics = run.data.metrics
    evaluation = policy["evaluation"]

    if run.info.status != "FINISHED":
        reasons.append("Evaluation did not finish successfully")

    # After a revocation, the evidence the model held before it failed
    # monitoring must not be reused: require a new evaluation.
    revoked_at = parse_timestamp(version.tags.get("revoked_at"))

    if version.tags.get("approval_status") == "revoked" and (
        revoked_at is None
        or run.info.start_time / 1000 <= revoked_at.timestamp()
    ):
        reasons.append(
            "Approval was revoked: run evaluate_models.py again "
            "before reapproval"
        )

    experiment = client.get_experiment_by_name(
        evaluation["experiment_name"]
    )

    if (
        experiment is None
        or run.info.experiment_id != experiment.experiment_id
    ):
        reasons.append("Invalid evaluation experiment")

    # The evidence must belong to this exact model version.
    if params.get("registry_version") != str(version.version):
        reasons.append("Evaluation run belongs to a different version")

    if params.get("model_id") != version.tags.get("model_id"):
        reasons.append("Evaluation run evaluated a different model")

    if params.get("suite_version") != str(evaluation["suite_version"]):
        reasons.append(
            f"Evaluation suite {params.get('suite_version')} does not "
            f"match required suite {evaluation['suite_version']}"
        )

    num_cases = metric_value(metrics, "num_cases")

    if num_cases != evaluation["required_tests"]:
        reasons.append(
            f"Test count {num_cases} does not match required "
            f"{evaluation['required_tests']}"
        )

    thresholds = policy["thresholds"]

    for metric, threshold_key in MINIMUM_METRICS:

        value = metric_value(metrics, metric)
        minimum = thresholds[threshold_key]

        if value is None:
            reasons.append(f"Missing metric: {metric}")

        elif value < minimum:
            reasons.append(
                f"{metric} {value:.0%} is below required {minimum:.0%}"
            )

    latency = metric_value(metrics, "mean_latency_ms")
    max_latency = thresholds["max_mean_latency_ms"]

    if latency is None:
        reasons.append("Missing metric: mean_latency_ms")

    elif latency > max_latency:
        reasons.append(
            f"mean_latency_ms {latency:.0f} exceeds maximum {max_latency}"
        )

    return not reasons, reasons, metrics


def format_metric(metrics, name):

    value = metric_value(metrics, name)

    if value is None:
        return "n/a"

    if name == "mean_latency_ms":
        return f"{value / 1000:.1f} s"

    return f"{value:.0%}"


def print_report(version, eligible, reasons, metrics):

    tags = version.tags

    print(
        f"\nVersion {version.version} | "
        f"{tags.get('provider')} {tags.get('model_id')} | "
        f"stage {version.current_stage} | "
        f"risk {tags.get('risk_tier')}"
    )

    if metrics:
        print(
            "  Quality {q} | Safety {s} | Tool calling {t} | "
            "Format {f} | API success {a} | Latency {l}".format(
                q=format_metric(metrics, "quality_accuracy"),
                s=format_metric(metrics, "safety_pass_rate"),
                t=format_metric(metrics, "tool_call_accuracy"),
                f=format_metric(metrics, "format_compliance"),
                a=format_metric(metrics, "api_success_rate"),
                l=format_metric(metrics, "mean_latency_ms"),
            )
        )

    if eligible:
        print("  DECISION: ELIGIBLE FOR APPROVAL")
    else:
        print("  DECISION: PROMOTION BLOCKED")
        for reason in reasons:
            print(f"    - {reason}")


def report_all(client, policy):

    versions = sorted(
        client.search_model_versions(f"name='{policy['model_name']}'"),
        key=lambda version: int(version.version)
    )

    if not versions:
        sys.exit("No registered model versions found.")

    for version in versions:

        if version.current_stage == "Archived":
            continue

        eligible, reasons, metrics = check_model(client, version, policy)

        print_report(version, eligible, reasons, metrics)


def approve(client, policy, version_number, reviewer):

    model_name = policy["model_name"]

    if policy["approval"]["human_approval_required"] and not reviewer:
        sys.exit("A --reviewer is required to approve a model.")

    try:
        version = client.get_model_version(model_name, version_number)
    except MlflowException:
        sys.exit(f"Version {version_number} does not exist.")

    eligible, reasons, metrics = check_model(client, version, policy)

    print_report(version, eligible, reasons, metrics)

    if not eligible:
        print("\nPromotion denied by governance policy.")
        sys.exit(1)

    already_production = version.current_stage == "Production"

    if (
        already_production
        and version.tags.get("approval_status") == "approved"
    ):
        print(f"\nVersion {version.version} is already approved in Production.")
        return

    previous = []

    # A revoked Production version is reapproved in place.
    if not already_production:

        previous = client.get_latest_versions(
            model_name, stages=["Production"]
        )

        client.transition_model_version_stage(
            name=model_name,
            version=version.version,
            stage="Production",
            archive_existing_versions=True
        )

    approval_tags = {
        "approval_status": "approved",
        "approved_by": reviewer,
        "approved_at": datetime.now(timezone.utc).isoformat(
            timespec="seconds"
        ),
        "approved_eval_run_id": version.tags["last_eval_run_id"],
        "approval_policy_version": str(policy["policy_version"]),
        "monitor_status": "not_run",
    }

    for key, value in approval_tags.items():
        client.set_model_version_tag(model_name, version.version, key, value)

    for item in previous:
        client.set_model_version_tag(
            model_name, item.version, "approval_status", "archived"
        )
        client.set_model_version_tag(
            model_name, item.version, "superseded_by", version.version
        )
        print(f"Archived previous Production version {item.version}")

    print("\nModel successfully approved.")
    print(f"Production version: {version.version}")
    print(f"Approved by: {reviewer}")


def main():

    parser = argparse.ArgumentParser(description=__doc__)

    parser.add_argument(
        "--approve",
        metavar="VERSION",
        help="Promote this eligible version to Production"
    )
    parser.add_argument(
        "--reviewer",
        help="Name recorded as the approver (audit label)"
    )

    args = parser.parse_args()

    if args.reviewer and not args.approve:
        parser.error("--reviewer is only used together with --approve")

    policy = load_policy()

    client = MlflowClient()

    print(
        f"Model Governance Gate | policy {policy['policy_version']} | "
        f"model {policy['model_name']}"
    )

    if args.approve:
        approve(client, policy, args.approve, args.reviewer)
    else:
        report_all(client, policy)


if __name__ == "__main__":
    main()
