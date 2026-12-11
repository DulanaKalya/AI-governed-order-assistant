from fastapi import APIRouter, Depends, HTTPException

from agent.auth import get_current_user
from agent.model_gateway import (
    ModelInferenceError,
    ModelNotApproved,
    ModelRegistryUnavailable,
    get_approved_model,
    governed_chat
)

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


def governance_http_error(error):

    if isinstance(error, ModelRegistryUnavailable):
        return HTTPException(status_code=503, detail=str(error))

    if isinstance(error, ModelNotApproved):
        return HTTPException(status_code=403, detail=str(error))

    return HTTPException(status_code=502, detail=str(error))


@router.get(
    "/status",
    summary="Retrieve the approved production model"
)
def model_status(user: dict = Depends(get_current_user)):

    try:
        return get_approved_model()

    except (ModelRegistryUnavailable, ModelNotApproved) as error:
        raise governance_http_error(error)


@router.post(
    "/smoke-test",
    summary="Execute a governed synthetic inference request"
)
def model_smoke_test(user: dict = Depends(get_current_user)):

    try:
        model, answer = governed_chat(
            SMOKE_TEST_PROMPT,
            system=SMOKE_TEST_SYSTEM
        )

    except (
        ModelRegistryUnavailable,
        ModelNotApproved,
        ModelInferenceError
    ) as error:
        raise governance_http_error(error)

    return {
        "model": model,
        "prompt": SMOKE_TEST_PROMPT,
        "response": answer
    }
