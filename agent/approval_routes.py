from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict

from agent.approvals import list_approvals, review_approval
from agent.model_routes import require_context

router = APIRouter(
    prefix="/approvals",
    tags=["Human Approval"]
)


class ReviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: Literal["approve", "reject"]


def require_admin_context(context: dict = Depends(require_context)):

    if context["role"] != "admin":
        raise HTTPException(403, "Administrator required")

    return context


@router.get("", summary="List approval requests (administrators)")
def get_approvals(
    status: Literal["pending", "approved_simulated", "rejected"] | None = None,
    context: dict = Depends(require_admin_context)
):
    return list_approvals(status)


@router.post(
    "/{request_id}/review",
    summary="Approve or reject a pending request (simulated execution)"
)
def review(
    request_id: str,
    body: ReviewRequest,
    context: dict = Depends(require_admin_context)
):
    return review_approval(
        request_id=request_id,
        decision=body.decision,
        reviewer=context["username"],
        role=context["role"],
        spiffe_id=context["spiffe_id"]
    )
