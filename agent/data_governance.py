
from agent.db import fetch_one
from agent.om_client import get_table_columns
from agent.policy_client import authorize_data


class DataAccessDenied(Exception):
    pass


def get_governed_order(order_id, role, spiffe_id):

    columns = get_table_columns("customers")

    decision = authorize_data(
        role=role,
        spiffe_id=spiffe_id,
        table="customers",
        columns=columns
    )

    if not decision["allow"]:
        raise DataAccessDenied("Data access denied by OPA")

    mask_columns = set(decision["mask_columns"])

    # Fail closed if mandatory PII tags are missing.
    required_sensitive = {"name", "email"}

    if not required_sensitive.issubset(mask_columns):
        raise RuntimeError(
            "Required sensitive data classification is missing"
        )

    order = fetch_one(
        """
        SELECT
            o.order_id,
            c.name AS customer_name,
            c.email,
            p.name AS product,
            o.status
        FROM orders o
        JOIN customers c
            ON o.customer_id = c.customer_id
        JOIN products p
            ON o.product_id = p.product_id
        WHERE o.order_id = :order_id
        """,
        {"order_id": order_id}
    )

    if order is None:
        return None

    # Map source column names to SQL result aliases.
    column_mapping = {
        "name": "customer_name",
        "email": "email"
    }

    for column in mask_columns:

        result_field = column_mapping.get(column, column)

        if result_field in order:
            order[result_field] = "***MASKED***"

    return order
