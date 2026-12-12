from fastapi import APIRouter, Depends, HTTPException, Request

from agent.auth import get_current_user, get_shopease_role
from agent.model_gateway import (
    ModelGovernanceError,
    ModelInferenceError,
    get_authorized_model,
    governed_chat
)
from agent.policy_client import ModelAccessDenied, ModelPolicyUnavailable
from agent.workload_identity import get_workload_identity

router = APIRouter(
    prefix="/model",
    tags=["Model Governance"]
)

# Fixed synthetic data: no customer information is sent to the provider.
SMOKE_TEST_SYSTEM = (
    "You are a ShopEase customer support assistant. "
    "Use only the information supplied. Answer in one word."
)
SMOKE_TEST_PROMPT = "Order 1001 has status shipped. What is its status?"


def require_context(request: Request, user: dict = Depends(get_current_user)):
    """Verified Keycloak role plus the SPIRE-verified workload identity."""

    role = get_shopease_role(user)

    request.state.actor_role = role

    try:
        spiffe_id = get_workload_identity()

    except Exception:
        raise HTTPException(
            status_code=503,
            detail="Workload identity unavailable"
        )

    return {
        "username": user["username"],
        "role": role,
        "spiffe_id": spiffe_id
    }


def governance_http_error(error):

    if isinstance(error, ModelAccessDenied):
        return HTTPException(status_code=403, detail=str(error))

    if isinstance(error, ModelInferenceError):
        return HTTPException(status_code=502, detail=str(error))

    # MLflow unavailable, no approved model, or OPA unavailable.
    return HTTPException(status_code=503, detail=str(error))


GOVERNANCE_ERRORS = (
    ModelGovernanceError,
    ModelAccessDenied,
    ModelPolicyUnavailable,
    ModelInferenceError
)


@router.get(
    "/status",
    summary="Retrieve the approved production model you may use"
)
def model_status(context: dict = Depends(require_context)):

    try:
        return get_authorized_model(
            role=context["role"],
            spiffe_id=context["spiffe_id"]
        )

    except GOVERNANCE_ERRORS as error:
        raise governance_http_error(error)


@router.post(
    "/smoke-test",
    summary="Execute a governed synthetic inference request"
)
def model_smoke_test(context: dict = Depends(require_context)):

    try:
        result = governed_chat(
            SMOKE_TEST_PROMPT,
            role=context["role"],
            spiffe_id=context["spiffe_id"],
            system=SMOKE_TEST_SYSTEM
        )

    except GOVERNANCE_ERRORS as error:
        raise governance_http_error(error)

    return {
        **result,
        "prompt": SMOKE_TEST_PROMPT
    }
