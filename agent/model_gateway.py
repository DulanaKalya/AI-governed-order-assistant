"""Runtime model governance gateway.

The agent may only call the LLM that the MLflow registry marks as the single
approved Production version. Every check fails closed: if MLflow cannot be
reached, returns something unexpected, or no version satisfies every rule,
inference is blocked and the LLM is never called.
"""

import os
from datetime import datetime, timedelta, timezone

import requests

from agent.config import get_config
from agent.operations import require_agent_enabled
from agent.policy_client import authorize_model
from agent.telemetry import observed_chat

MLFLOW_URL = os.getenv(
    "MLFLOW_TRACKING_URI",
    "http://mlflow:5000"
).rstrip("/")

# From config/: the model card and approval policy define the model name,
# the policy version and the only models the runtime may ever call.
_CONFIG = get_config()
_GATEWAY = _CONFIG.settings.model_gateway

MODEL_NAME = _CONFIG.model_name
APPROVAL_POLICY_VERSION = _CONFIG.approval_policy.policy_version
ALLOWED_MODELS = _CONFIG.allowed_models

# Evidence must be refreshed by monitor_model.py at least this often.
MAX_EVALUATION_AGE_HOURS = _GATEWAY.max_evaluation_age_hours
MAX_EVALUATION_AGE = timedelta(hours=MAX_EVALUATION_AGE_HOURS)
CLOCK_SKEW = timedelta(minutes=_GATEWAY.clock_skew_minutes)

REQUEST_TIMEOUT = _GATEWAY.registry_timeout_seconds
MAX_PAGES = _GATEWAY.registry_max_pages


class ModelGovernanceError(Exception):
    """Inference is not permitted."""


class ModelRegistryUnavailable(ModelGovernanceError):
    """MLflow could not be reached or returned an invalid response."""


class ModelNotApproved(ModelGovernanceError):
    """No model version satisfies the runtime approval rules."""


class ModelInferenceError(Exception):
    """The approved model's provider request failed."""


def get_model_versions():

    versions = []

    params = {
        "filter": f"name = '{MODEL_NAME}'",
        "max_results": 100
    }

    seen_tokens = set()

    try:
        for _ in range(MAX_PAGES):

            response = requests.get(
                f"{MLFLOW_URL}/api/2.0/mlflow/model-versions/search",
                params=params,
                timeout=REQUEST_TIMEOUT
            )

            response.raise_for_status()

            body = response.json()

            page = body.get("model_versions", [])

            if not isinstance(page, list):
                raise ValueError("model_versions is not a list")

            versions.extend(page)

            token = body.get("next_page_token")

            if not token:
                return versions

            if token in seen_tokens:
                raise ValueError("Repeated pagination token")

            seen_tokens.add(token)
            params["page_token"] = token

    except (requests.RequestException, ValueError, AttributeError) as error:
        raise ModelRegistryUnavailable(
            "MLflow registry is unavailable or invalid"
        ) from error

    raise ModelRegistryUnavailable(
        "MLflow registry is unavailable or invalid"
    )


def version_tags(version):

    tags = version.get("tags") or []

    return {
        tag.get("key"): tag.get("value")
        for tag in tags
        if isinstance(tag, dict)
    }


def check_runtime_approval(version):
    """Return the reasons this Production version may not be used."""

    tags = version_tags(version)
    reasons = []

    if version.get("status") != "READY":
        reasons.append("model version is not ready")

    if tags.get("approval_status") != "approved":
        reasons.append("model version is not approved")

    if not tags.get("approved_by"):
        reasons.append("approval has no recorded reviewer")

    if tags.get("approval_policy_version") != APPROVAL_POLICY_VERSION:
        reasons.append("approval used a different policy version")

    approved_run = tags.get("approved_eval_run_id")

    if not approved_run or approved_run != tags.get("last_eval_run_id"):
        # The model was re-evaluated after approval, and the new evaluation
        # has not been approved.
        reasons.append("latest evaluation is not the approved evaluation")

    if (tags.get("provider"), tags.get("model_id")) not in ALLOWED_MODELS:
        reasons.append("model provider or model ID is not allowed")

    reasons.extend(check_monitoring(tags))

    return reasons


def parse_utc(value):

    try:
        timestamp = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return None

    return timestamp if timestamp.tzinfo else None


def check_monitoring(tags, now=None):
    """Block models whose monitoring failed, is running or is stale."""

    monitor_status = tags.get("monitor_status", "not_run")

    if monitor_status not in {"not_run", "passed"}:
        return [f"model monitoring is {monitor_status}"]

    # Newly approved models count from the approval; monitored ones from
    # their last successful check.
    if monitor_status == "passed":
        checked_at = parse_utc(tags.get("monitor_checked_at"))
    else:
        checked_at = parse_utc(tags.get("approved_at"))

    if checked_at is None:
        return ["evaluation timestamp is missing or invalid"]

    now = now or datetime.now(timezone.utc)
    age = now - checked_at

    if age < -CLOCK_SKEW:
        return ["evaluation timestamp is in the future"]

    if age > MAX_EVALUATION_AGE:
        return [
            f"evaluation evidence is older than "
            f"{MAX_EVALUATION_AGE_HOURS} hours"
        ]

    return []


def get_approved_model():

    production = [
        version for version in get_model_versions()
        if isinstance(version, dict)
        and version.get("current_stage") == "Production"
    ]

    if not production:
        raise ModelNotApproved("No approved production model")

    if len(production) > 1:
        raise ModelNotApproved("Multiple production models found")

    version = production[0]

    reasons = check_runtime_approval(version)

    if reasons:
        raise ModelNotApproved(
            "Production model blocked: " + "; ".join(reasons)
        )

    tags = version_tags(version)

    return {
        "name": MODEL_NAME,
        "version": version.get("version"),
        "provider": tags["provider"],
        "model_id": tags["model_id"],
        "stage": version["current_stage"],
        "risk_tier": tags.get("risk_tier"),
        "approval_status": tags["approval_status"],
        "approved_by": tags["approved_by"],
        "approved_at": tags.get("approved_at"),
        "monitor_status": tags.get("monitor_status", "not_run"),
        "monitor_checked_at": tags.get("monitor_checked_at"),
        "evaluation_run_id": tags["approved_eval_run_id"]
    }


def get_authorized_model(role, spiffe_id):
    """Approved Production model that OPA permits for this user and workload."""

    model = get_approved_model()

    authorize_model(
        role=role,
        spiffe_id=spiffe_id,
        model=model
    )

    return model


def governed_chat(prompt, *, role, spiffe_id, system=None):
    """Call the approved Production model after MLflow approval and OPA
    authorization; callers cannot choose a model."""

    # Kill switch first: a suspended agent makes no registry, policy or
    # provider calls at all.
    require_agent_enabled()

    model = get_authorized_model(role=role, spiffe_id=spiffe_id)

    try:
        answer = observed_chat(
            model=model,
            prompt=prompt,
            system=system
        )

    except Exception as error:
        raise ModelInferenceError(
            "LLM provider request failed"
        ) from error

    return {
        "model": model,
        "response": answer
    }
