"""Persistent human-in-the-loop approval requests.

Sensitive actions are never executed by the agent: it records a pending
request, and an independent administrator reviews it. Approval is
simulated: no payment is transferred and no customer record is deleted.
"""

from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import text

from agent.agt_client import check_agt
from agent.db import get_engine
from agent.operations import require_agent_enabled
from agent.policy_client import authorize_tool

SUPPORTED_ACTIONS = {"issue_refund", "purge_customer_data"}

COLUMNS = """
    id, action, order_id, requested_by, reviewed_by, status,
    created_at, reviewed_at
"""


def create_approval(action, username, order_id=None):

    if action not in SUPPORTED_ACTIONS:
        raise ValueError("Unsupported action")

    if not username:
        raise ValueError("Requester identity is required")

    with get_engine().begin() as conn:
        row = conn.execute(
            text(f"""
                INSERT INTO approval_requests
                    (id, action, order_id, requested_by)
                VALUES
                    (:id, :action, :order_id, :username)
                RETURNING {COLUMNS}
            """),
            {
                "id": str(uuid4()),
                "action": action,
                "order_id": order_id,
                "username": username
            }
        ).mappings().one()

    return dict(row)


def list_approvals(status=None):

    query = f"SELECT {COLUMNS} FROM approval_requests"
    params = {}

    if status:
        query += " WHERE status = :status"
        params["status"] = status

    query += " ORDER BY created_at DESC LIMIT 200"

    with get_engine().connect() as conn:
        rows = conn.execute(text(query), params).mappings().all()

    return [dict(row) for row in rows]


def review_approval(request_id, decision, reviewer, role, spiffe_id):

    require_agent_enabled()

    if decision not in {"approve", "reject"}:
        raise HTTPException(422, "Decision must be approve or reject")

    with get_engine().begin() as conn:

        # Lock the row so two reviewers cannot decide the same request.
        request = conn.execute(
            text(f"""
                SELECT {COLUMNS}
                FROM approval_requests
                WHERE id = :id
                FOR UPDATE
            """),
            {"id": request_id}
        ).mappings().first()

        if request is None:
            raise HTTPException(404, "Approval request not found")

        if request["status"] != "pending":
            raise HTTPException(409, "Approval request was already reviewed")

        # Separation of duties: nobody approves their own request.
        if request["requested_by"] == reviewer:
            raise HTTPException(403, "Requesters cannot review their own requests")

        # The reviewer must be permitted to perform the action themselves.
        decision_result = authorize_tool(role, spiffe_id, request["action"])

        if decision_result.get("allow") is not True:
            raise HTTPException(403, "Reviewer is not authorized for this action")

        if decision == "approve":
            check_agt(request["action"], "simulate")

        status = "approved_simulated" if decision == "approve" else "rejected"

        row = conn.execute(
            text(f"""
                UPDATE approval_requests
                SET status = :status,
                    reviewed_by = :reviewer,
                    reviewed_at = NOW()
                WHERE id = :id
                RETURNING {COLUMNS}
            """),
            {"id": request_id, "status": status, "reviewer": reviewer}
        ).mappings().one()

    return dict(row)
