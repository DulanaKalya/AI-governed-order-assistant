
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
