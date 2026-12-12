import os

import requests
from fastapi import HTTPException

AGT_URL = os.getenv("AGT_URL", "http://agt:8090").rstrip("/")


def check_agt(tool, mode):
    """Fail closed: only an explicit allow from AGT permits the operation."""

    try:
        response = requests.post(
            f"{AGT_URL}/check",
            json={"tool": tool, "mode": mode},
            timeout=5
        )

        response.raise_for_status()

        result = response.json()

        if not isinstance(result, dict):
            raise ValueError("Invalid AGT response")

    except (requests.RequestException, ValueError):
        raise HTTPException(503, "Runtime governance unavailable")

    if result.get("allow") is not True:
        raise HTTPException(403, "AGT runtime policy denied operation")

    return result
