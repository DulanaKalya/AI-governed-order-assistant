import re

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from agent.agents.specialists import AgentAccessDenied
from agent.agents.workflow import workflow
from agent.model_gateway import ModelGovernanceError, ModelInferenceError
from agent.model_routes import require_context
from agent.policy_client import ModelAccessDenied, ModelPolicyUnavailable

router = APIRouter(
    prefix="/agent",
    tags=["ShopEase AI Agent"]
)

# Basic screening only, so email addresses are not sent to the LLM provider.
# Not a complete PII or prompt-injection defence (Guardrails come next).
EMAIL_PATTERN = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")

MODEL_FIELDS = ("name", "version", "provider", "model_id", "risk_tier")


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message: str = Field(min_length=1, max_length=500)


@router.post(
    "/chat",
    summary="Authenticated multi-agent chatbot endpoint"
)
def chat(request: ChatRequest, context: dict = Depends(require_context)):

    message = request.message.strip()

    if not message:
        raise HTTPException(status_code=422, detail="Message is empty")

    if EMAIL_PATTERN.search(message):
        raise HTTPException(
            status_code=400,
            detail="Do not include personal information such as email addresses"
        )

    try:
        state = workflow.invoke({
            "message": message,
            "username": context["username"],
            "role": context["role"],
            "spiffe_id": context["spiffe_id"]
        })

    except (AgentAccessDenied, ModelAccessDenied) as error:
        raise HTTPException(status_code=403, detail=str(error))

    except (ModelGovernanceError, ModelPolicyUnavailable) as error:
        raise HTTPException(status_code=503, detail=str(error))

    except ModelInferenceError as error:
        raise HTTPException(status_code=502, detail=str(error))

    except Exception:
        raise HTTPException(
            status_code=503,
            detail="Governed agent workflow failed"
        )

    response = {
        "agent": state["route"],
        "status": state["status"],
        "answer": state["answer"],
        "model": {key: state["model"].get(key) for key in MODEL_FIELDS}
    }

    if state.get("data") is not None:
        response["data"] = state["data"]

    return response
