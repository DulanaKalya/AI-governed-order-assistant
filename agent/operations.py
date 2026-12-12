"""Emergency kill switch backed by PostgreSQL.

Fail closed: if the state cannot be read, agent execution is blocked.
"""

from fastapi import HTTPException
from sqlalchemy import text

from agent.db import get_engine

# Tells clients which governance control stopped a request.
KILL_SWITCH = {"X-Governance-Control": "kill_switch"}


def get_operational_state():

    with get_engine().connect() as conn:
        state = conn.execute(
            text("""
                SELECT enabled, updated_by, updated_at
                FROM operational_state
                WHERE id = 1
            """)
        ).mappings().first()

    if state is None:
        raise HTTPException(503, "Operational state unavailable")

    return dict(state)


def require_agent_enabled():

    try:
        state = get_operational_state()

    except HTTPException:
        raise

    except Exception:
        raise HTTPException(
            503, "Operational state unavailable", headers=KILL_SWITCH
        )

    if state["enabled"] is not True:
        raise HTTPException(
            503,
            "AI agent execution is suspended by an administrator",
            headers=KILL_SWITCH
        )


def set_agent_enabled(enabled, username):

    with get_engine().begin() as conn:
        state = conn.execute(
            text("""
                UPDATE operational_state
                SET enabled = :enabled,
                    updated_by = :username,
                    updated_at = NOW()
                WHERE id = 1
                RETURNING enabled, updated_by, updated_at
            """),
            {"enabled": enabled, "username": username}
        ).mappings().first()

    if state is None:
        raise HTTPException(503, "Operational state unavailable")

    return dict(state)
