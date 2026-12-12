"""Records every governed request in the hash-chained audit log.

Only metadata is recorded (who, what endpoint, outcome, latency), never
request bodies, prompts or customer data.

Prototype limitation: the audit write happens after the request is handled.
A real system would need transactional auditing or a durable outbox so an
audit failure cannot leave an unrecorded external action.
"""

import logging
import time
from uuid import uuid4

from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from agent.audit import append_event
from agent.config import get_config

logger = logging.getLogger("shopease.audit")

# Configured in config/settings.yaml (audit.audited_prefixes).
AUDITED_PREFIXES = get_config().settings.audit.audited_prefixes


def outcome(status_code):

    if status_code < 400:
        return "success"

    if status_code < 500:
        return "rejected"

    return "failure"


async def governance_audit_middleware(request, call_next):

    if not request.url.path.startswith(AUDITED_PREFIXES):
        return await call_next(request)

    request_id = str(uuid4())
    start = time.perf_counter()

    try:
        response = await call_next(request)
        status_code = response.status_code

    except Exception:
        logger.exception("Unhandled error in governed request")
        response = JSONResponse(
            status_code=500,
            content={"detail": "Internal server error"}
        )
        status_code = 500

    event = {
        "request_id": request_id,
        "method": request.method,
        "path": request.url.path,
        "actor": getattr(request.state, "actor", None),
        "actor_role": getattr(request.state, "actor_role", None),
        "status_code": status_code,
        "outcome": outcome(status_code),
        "latency_ms": round((time.perf_counter() - start) * 1000, 1)
    }

    try:
        await run_in_threadpool(append_event, event)

    except Exception:
        # Do not hide the response the caller already caused; report loudly.
        logger.exception("AUDIT WRITE FAILED for request %s", request_id)

    response.headers["X-Request-ID"] = request_id

    return response
