from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict

from agent.audit import verify_chain
from agent.model_routes import require_context
from agent.operational_monitor import generate_report
from agent.operations import get_operational_state, set_agent_enabled

router = APIRouter(
    prefix="/ops",
    tags=["Operational Governance"]
)


class KillSwitchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool


def require_admin(context: dict = Depends(require_context)):

    if context["role"] != "admin":
        raise HTTPException(403, "Administrator required")

    return context


@router.get("/status", summary="Agent operational state")
def operational_status(context: dict = Depends(require_admin)):

    return get_operational_state()


@router.post("/kill-switch", summary="Suspend or resume AI agent execution")
def kill_switch(body: KillSwitchRequest, context: dict = Depends(require_admin)):

    return set_agent_enabled(body.enabled, context["username"])


@router.get("/audit/verify", summary="Verify the audit hash chain")
def audit_verify(context: dict = Depends(require_admin)):

    return verify_chain()


@router.get("/report", summary="Operational monitoring report (24 hours)")
def monitoring_report(context: dict = Depends(require_admin)):

    return generate_report()
