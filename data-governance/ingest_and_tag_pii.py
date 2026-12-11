
import os

import requests
from sqlalchemy import inspect

from agent import om_client
from agent.db import get_engine

SERVICE_NAME = "shopease-source"
DATABASE_NAME = "shopease"
SCHEMA_NAME = "public"

TABLES = [
    "customers",
    "products",
    "orders"
]

PII_COLUMNS = {
    "customers": ["name", "email"]
}

GOVERNANCE_BOT = "shopease-governance-bot"
READER_POLICY = "ShopEaseMetadataReaderPolicy"
READER_ROLE = "ShopEaseMetadataReader"


def ensure_bot_reader_access():
    # Least privilege: the agent's bot token may only view basic table
    # metadata (columns and tags). Without this role OpenMetadata returns
    # 403 "operations [ViewBasic] not allowed" to the agent.

    om_client.create_or_update(
        "/policies",
        {
            "name": READER_POLICY,
            "description": (
                "Read-only access to table metadata and PII tags."
            ),
            "rules": [
                {
                    "name": "ReadTableMetadata",
                    "resources": ["table"],
                    "operations": ["ViewBasic"],
                    "effect": "allow"
                }
            ]
        }
    )

    role = om_client.create_or_update(
        "/roles",
        {
            "name": READER_ROLE,
            "displayName": "ShopEase Metadata Reader",
            "description": (
                "Read-only access to table metadata and PII tags "
                "for the governance bot."
            ),
            "policies": [READER_POLICY]
        }
    )

    response = requests.get(
        f"{om_client.BASE_URL}/users/name/{GOVERNANCE_BOT}",
        headers=om_client.headers(),
        params={"fields": "roles"},
        timeout=15
    )

    if response.status_code == 404:
        print(
            f"WARNING: bot user '{GOVERNANCE_BOT}' not found; create the "
            f"bot in OpenMetadata, then rerun to grant {READER_ROLE}"
        )
        return

    response.raise_for_status()
    user = response.json()

    roles = [
        {"id": item["id"], "type": "role"}
        for item in user.get("roles", [])
    ]

    if any(item["id"] == role["id"] for item in roles):
        print(f"Bot access: {GOVERNANCE_BOT} already has {READER_ROLE}")
        return

    roles.append({"id": role["id"], "type": "role"})

    om_client.patch(
        "/users",
        user["id"],
        [{"op": "add", "path": "/roles", "value": roles}]
    )

    print(f"Bot access: granted {READER_ROLE} to {GOVERNANCE_BOT}")


def reflect_columns(table_name):

    inspector = inspect(get_engine())

    columns = []

    for column in inspector.get_columns(table_name):

        sql_type = str(column["type"]).upper()

        if "INT" in sql_type:
            om_type = "INT"

        elif "TIMESTAMP" in sql_type:
            om_type = "TIMESTAMP"

        elif "DATE" in sql_type:
            om_type = "DATE"

        else:
            om_type = "STRING"

        columns.append({
            "name": column["name"],
            "dataType": om_type
        })

    return columns


def main():

    service = om_client.create_or_update(
        "/services/databaseServices",
        {
            "name": SERVICE_NAME,
            "serviceType": "Postgres",
            "connection": {
                "config": {
                    "type": "Postgres",
                    "scheme": "postgresql+psycopg2",
                    "username": "dashboard_viewer",
                    "authType": {
                        "password": os.environ[
                            "DASHBOARD_DB_PASSWORD"
                        ]
                    },
                    "hostPort": "app-db:5432",
                    "database": DATABASE_NAME
                }
            }
        }
    )

    database = om_client.create_or_update(
        "/databases",
        {
            "name": DATABASE_NAME,
            "service": service["fullyQualifiedName"]
        }
    )

    schema = om_client.create_or_update(
        "/databaseSchemas",
        {
            "name": SCHEMA_NAME,
            "database": database["fullyQualifiedName"]
        }
    )

    tables = {}

    for table_name in TABLES:

        columns = reflect_columns(table_name)

        table = om_client.create_or_update(
            "/tables",
            {
                "name": table_name,
                "databaseSchema": schema["fullyQualifiedName"],
                "columns": columns,
                "description": (
                    f"ShopEase {table_name} table"
                )
            }
        )

        tables[table_name] = table

        print(f"Cataloged: {table['fullyQualifiedName']}")

    for table_name, sensitive_columns in PII_COLUMNS.items():

        table = tables[table_name]

        operations = []

        for index, column in enumerate(table["columns"]):

            if column["name"] in sensitive_columns:

                operations.append({
                    "op": "add",
                    "path": f"/columns/{index}/tags",
                    "value": [
                        {
                            "tagFQN": "PII.Sensitive",
                            "source": "Classification",
                            "labelType": "Manual",
                            "state": "Confirmed"
                        }
                    ]
                })

        if operations:

            om_client.patch(
                "/tables",
                table["id"],
                operations
            )

            print(
                f"PII classified: {table_name} "
                f"{sensitive_columns}"
            )

    om_client.add_lineage(
        tables["customers"]["id"],
        tables["orders"]["id"]
    )

    om_client.add_lineage(
        tables["products"]["id"],
        tables["orders"]["id"]
    )

    print("Lineage registered successfully")

    ensure_bot_reader_access()

    print("Metadata ingestion completed")


if __name__ == "__main__":
    main()
