"""SHA-256 hash-chained governance audit log.

Each event stores the previous event's hash, so editing or deleting a
historical record breaks verification of every later record. This is
tamper-evident, not tamper-proof: someone able to rewrite the whole table
could also recompute the chain.
"""

import hashlib
import json
from datetime import datetime, timezone

from sqlalchemy import text

from agent.db import get_engine

GENESIS_HASH = "0" * 64

# Arbitrary constant key for the transaction-level advisory lock.
AUDIT_LOCK_KEY = 728_345_901


def calculate_hash(previous_hash, payload):

    return hashlib.sha256(
        f"{previous_hash}\n{payload}".encode("utf-8")
    ).hexdigest()


def append_event(event):

    event = {
        **event,
        "timestamp": datetime.now(timezone.utc).isoformat()
    }

    payload = json.dumps(event, sort_keys=True, separators=(",", ":"))

    with get_engine().begin() as conn:

        # Serialize writers so concurrent requests cannot fork the chain.
        conn.execute(
            text("SELECT pg_advisory_xact_lock(:key)"),
            {"key": AUDIT_LOCK_KEY}
        )

        previous_hash = conn.execute(
            text("""
                SELECT event_hash
                FROM governance_audit
                ORDER BY seq DESC
                LIMIT 1
            """)
        ).scalar() or GENESIS_HASH

        event_hash = calculate_hash(previous_hash, payload)

        conn.execute(
            text("""
                INSERT INTO governance_audit
                    (payload, previous_hash, event_hash)
                VALUES
                    (:payload, :previous_hash, :event_hash)
            """),
            {
                "payload": payload,
                "previous_hash": previous_hash,
                "event_hash": event_hash
            }
        )

    return event_hash


def verify_chain():

    with get_engine().connect() as conn:
        rows = conn.execute(
            text("""
                SELECT seq, payload, previous_hash, event_hash
                FROM governance_audit
                ORDER BY seq
            """)
        ).mappings().all()

    expected_previous = GENESIS_HASH

    for row in rows:

        if row["previous_hash"] != expected_previous:
            return {
                "valid": False,
                "total_events": len(rows),
                "broken_at_seq": row["seq"],
                "reason": "previous_hash does not match the prior event"
            }

        if calculate_hash(row["previous_hash"], row["payload"]) != row["event_hash"]:
            return {
                "valid": False,
                "total_events": len(rows),
                "broken_at_seq": row["seq"],
                "reason": "event_hash does not match the event payload"
            }

        expected_previous = row["event_hash"]

    return {
        "valid": True,
        "total_events": len(rows),
        "latest_hash": expected_previous
    }


if __name__ == "__main__":
    print(json.dumps(verify_chain(), indent=2))
