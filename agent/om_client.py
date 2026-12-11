
import os
import base64
import time

import requests

BASE_URL = os.getenv(
    "OPENMETADATA_URL",
    "http://openmetadata-server:8585/api"
).rstrip("/") + "/v1"

_token_cache = {}


def get_token():

    if (
        "token" in _token_cache
        and time.time() < _token_cache["expires_at"]
    ):
        return _token_cache["token"]

    email = os.environ["OPENMETADATA_ADMIN_EMAIL"]
    password = os.environ["OPENMETADATA_ADMIN_PASSWORD"]

    encoded_password = base64.b64encode(
        password.encode()
    ).decode()

    response = requests.post(
        f"{BASE_URL}/users/login",
        json={
            "email": email,
            "password": encoded_password
        },
        timeout=15
    )

    response.raise_for_status()

    token = response.json()["accessToken"]

    _token_cache["token"] = token
    _token_cache["expires_at"] = time.time() + 3000

    return token


def headers(content_type="application/json"):

    return {
        "Content-Type": content_type,
        "Authorization": f"Bearer {get_token()}"
    }


def create_or_update(endpoint, payload):

    response = requests.put(
        f"{BASE_URL}{endpoint}",
        headers=headers(),
        json=payload,
        timeout=20
    )

    response.raise_for_status()

    return response.json()


def patch(endpoint, entity_id, operations):

    response = requests.patch(
        f"{BASE_URL}{endpoint}/{entity_id}",
        headers=headers("application/json-patch+json"),
        json=operations,
        timeout=20
    )

    response.raise_for_status()

    return response.json()


def add_lineage(from_id, to_id):

    payload = {
        "edge": {
            "fromEntity": {
                "id": from_id,
                "type": "table"
            },
            "toEntity": {
                "id": to_id,
                "type": "table"
            }
        }
    }

    response = requests.put(
        f"{BASE_URL}/lineage",
        headers=headers(),
        json=payload,
        timeout=20
    )

    response.raise_for_status()


def get_table_columns(table_name):

    fqn = f"shopease-source.shopease.public.{table_name}"

    token = os.environ["OPENMETADATA_READ_TOKEN"]

    response = requests.get(
        f"{BASE_URL}/tables/name/{fqn}",
        headers={
            "Authorization": f"Bearer {token}"
        },
        params={
            "fields": "columns,tags"
        },
        timeout=10
    )

    response.raise_for_status()

    columns = response.json()["columns"]

    return [
        {
            "name": column["name"],
            "tags": [
                tag["tagFQN"]
                for tag in column.get("tags", [])
            ]
        }
        for column in columns
    ]
