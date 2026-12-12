"""Operational monitoring report over the last 24 hours of audit events.

Run: python -m agent.operational_monitor
Exit code 0 when healthy, 1 when the report contains alerts. Alerts are part
of the report only; no email or Slack delivery is implemented.
"""

import json
import sys
from datetime import datetime, timedelta, timezone
from statistics import mean

from sqlalchemy import text

from agent.audit import verify_chain
from agent.config import get_config
from agent.db import get_engine
from agent.operations import get_operational_state

# Window and alert thresholds live in config/settings.yaml.
_MONITORING = get_config().settings.monitoring

WINDOW_HOURS = _MONITORING.window_hours
AGENT_PATH = _MONITORING.agent_path
MAX_FAILURE_RATE = _MONITORING.max_failure_rate
MAX_REJECTION_RATE = _MONITORING.max_rejection_rate
MIN_REQUESTS_FOR_RATES = _MONITORING.min_requests_for_rates


def load_events(cutoff):

    with get_engine().connect() as conn:
        payloads = conn.execute(
            text("SELECT payload FROM governance_audit ORDER BY seq")
        ).scalars().all()

    events = []

    for payload in payloads:

        try:
            event = json.loads(payload)
            timestamp = datetime.fromisoformat(event["timestamp"])
        except (ValueError, KeyError, TypeError):
            continue

        if timestamp >= cutoff:
            events.append(event)

    return events


def summarize(events):

    total = len(events)
    counts = {
        name: sum(1 for event in events if event.get("outcome") == name)
        for name in ("success", "rejected", "failure")
    }
    latencies = [
        event["latency_ms"] for event in events
        if isinstance(event.get("latency_ms"), (int, float))
    ]

    return {
        "total_requests": total,
        "successful": counts["success"],
        "security_rejections": counts["rejected"],
        "service_failures": counts["failure"],
        "failure_rate": round(counts["failure"] / total, 4) if total else 0.0,
        "rejection_rate": round(counts["rejected"] / total, 4) if total else 0.0,
        "average_latency_ms": round(mean(latencies), 1) if latencies else 0.0
    }


def build_alerts(agent, chain, agent_enabled):

    alerts = []

    if not chain.get("valid"):
        alerts.append({
            "severity": "critical",
            "message": "Audit hash chain verification failed",
            "detail": chain
        })

    if agent_enabled is not True:
        alerts.append({
            "severity": "warning",
            "message": "AI agent execution is suspended (kill switch)"
        })

    if agent["total_requests"] >= MIN_REQUESTS_FOR_RATES:

        if agent["failure_rate"] > MAX_FAILURE_RATE:
            alerts.append({
                "severity": "warning",
                "message": (
                    f"Agent failure rate {agent['failure_rate']:.0%} exceeds "
                    f"{MAX_FAILURE_RATE:.0%}"
                )
            })

        if agent["rejection_rate"] > MAX_REJECTION_RATE:
            alerts.append({
                "severity": "warning",
                "message": (
                    f"Agent rejection rate {agent['rejection_rate']:.0%} "
                    f"exceeds {MAX_REJECTION_RATE:.0%}: possible abuse"
                )
            })

    return alerts


def generate_report():

    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(hours=WINDOW_HOURS)

    events = load_events(cutoff)
    agent_events = [e for e in events if e.get("path") == AGENT_PATH]

    chain = verify_chain()

    try:
        state = get_operational_state()
        agent_enabled = state["enabled"]
    except Exception:
        state = None
        agent_enabled = None

    agent = summarize(agent_events)
    alerts = build_alerts(agent, chain, agent_enabled)

    return {
        "generated_at": now.isoformat(timespec="seconds"),
        "window_hours": WINDOW_HOURS,
        "agent_requests": agent,
        "all_governed_requests": summarize(events),
        "audit_chain": {
            "valid": chain.get("valid"),
            "total_events": chain.get("total_events")
        },
        "agent_status": (
            "unknown" if agent_enabled is None
            else "enabled" if agent_enabled else "suspended"
        ),
        "status": "alert" if alerts else "operational",
        "alerts": alerts
    }


if __name__ == "__main__":
    report = generate_report()
    print(json.dumps(report, indent=2, default=str))
    sys.exit(1 if report["alerts"] else 0)
