
import os

import requests

OPA_URL = os.getenv("OPA_URL", "http://opa:8181")


def authorize_tool(
    role: str,
    spiffe_id: str,
    tool: str
) -> dict:

    payload = {
        "input": {
            "subject": {
                "role": role,
                "spiffe_id": spiffe_id
            },
            "action": "invoke_tool",
            "tool": tool
        }
    }

    response = requests.post(
        f"{OPA_URL}/v1/data/governance/tool_access/decision",
        json=payload,
        timeout=5
    )

    response.raise_for_status()

    result = response.json()["result"]

    if type(result.get("allow")) is not bool:
        raise ValueError("Invalid OPA decision")

    return result

def authorize_data(role, spiffe_id, table, columns):

    payload = {
        "input": {
            "subject": {
                "role": role,
                "spiffe_id": spiffe_id
            },
            "action": "read",
            "table": table,
            "columns": columns
        }
    }

    response = requests.post(
        f"{OPA_URL}/v1/data/governance/data_access/decision",
        json=payload,
        timeout=5
    )

    response.raise_for_status()

    result = response.json()["result"]

    if (
        type(result.get("allow")) is not bool
        or not isinstance(result.get("mask_columns"), list)
    ):
        raise ValueError("Invalid data governance decision")

    return result


class ModelAccessDenied(Exception):
    """OPA denied this user and workload access to the model."""


class ModelPolicyUnavailable(Exception):
    """OPA could not be reached or returned an invalid decision."""


def authorize_model(role, spiffe_id, model):
    """Fail closed: anything but an explicit allow=true blocks the model."""

    payload = {
        "input": {
            "role": role,
            "spiffe_id": spiffe_id,
            "model": {
                "name": model["name"],
                "version": model["version"],
                "provider": model["provider"],
                "model_id": model["model_id"],
                "stage": model["stage"],
                "approval_status": model["approval_status"],
                "risk_tier": model["risk_tier"]
            }
        }
    }

    try:
        response = requests.post(
            f"{OPA_URL}/v1/data/shopease/model_access/decision",
            json=payload,
            timeout=5
        )

        response.raise_for_status()

        result = response.json()["result"]

        if type(result.get("allow")) is not bool:
            raise ValueError("Invalid OPA decision")

    except (requests.RequestException, KeyError, ValueError,
            AttributeError) as error:
        raise ModelPolicyUnavailable(
            "Model authorization policy is unavailable"
        ) from error

    if result["allow"] is not True:
        raise ModelAccessDenied(
            result.get("reason") or "Model access denied by policy"
        )

    return result
