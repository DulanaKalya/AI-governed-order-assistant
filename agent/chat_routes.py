import json

from fastapi import APIRouter, Depends, HTTPException
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel, ConfigDict, Field

from agent.agents.specialists import AgentAccessDenied
from agent.agents.workflow import workflow
from agent.config import get_config
from agent.model_gateway import ModelGovernanceError, ModelInferenceError
from agent.model_routes import require_context
from agent.policy_client import ModelAccessDenied, ModelPolicyUnavailable
from agent.runtime_guardrails import (
    GuardrailViolation,
    validate_input,
    validate_output
)
from agent.telemetry import agent_trace

router = APIRouter(
    prefix="/agent",
    tags=["ShopEase AI Agent"]
)

MODEL_FIELDS = ("name", "version", "provider", "model_id", "risk_tier")

MAX_MESSAGE_LENGTH = get_config().settings.chat.max_message_length

# Controls every routed request passes, in order; specialists add their own.
BASE_CONTROLS = [
    "identity", "guardrails_input", "kill_switch", "model_approval",
    "model_policy"
]
SPECIALIST_CONTROLS = {
    "order_agent": ["route_policy", "tool_policy", "runtime", "data_masking"],
    "billing_agent": ["route_policy", "tool_policy", "runtime", "human_approval"],
    "admin_agent": ["route_policy", "tool_policy", "runtime", "human_approval"],
    "unsupported": []
}


def blocked(status_code, detail, control):
    """Error that also names the governance control that stopped it."""

    return HTTPException(
        status_code=status_code,
        detail=detail,
        headers={"X-Governance-Control": control}
    )


def access_control(error):

    action = getattr(error, "action", None) or ""

    if action == "data_access":
        return "data_masking"

    return "route_policy" if action.startswith("route:") else "tool_policy"


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message: str = Field(min_length=1, max_length=MAX_MESSAGE_LENGTH)


@router.post(
    "/chat",
    summary="Authenticated multi-agent chatbot endpoint"
)
def chat(request: ChatRequest, context: dict = Depends(require_context)):

    message = request.message.strip()

    if not message:
        raise HTTPException(status_code=422, detail="Message is empty")

    stage = "guardrails_input"

    try:
        # Input guardrails run before any LLM call.
        validate_input(message)

        with agent_trace() as trace:

            # Recorded up front so failed and blocked runs are attributed too.
            if trace is not None:
                trace.update(metadata={"role": context["role"]})

            result = workflow.invoke({
                "message": message,
                "username": context["username"],
                "role": context["role"],
                "spiffe_id": context["spiffe_id"]
            })

            if trace is not None:
                trace.update(
                    metadata={
                        "role": context["role"],
                        "agent": result.get("route"),
                        "status": result.get("status")
                    }
                )

        # Output guardrails check everything returned to the caller.
        stage = "guardrails_output"
        validate_output(
            json.dumps(
                jsonable_encoder({
                    "answer": result.get("answer"),
                    "data": result.get("data")
                })
            )
        )

    except HTTPException:
        # Kill switch, AGT and approval errors already carry their status.
        raise

    except GuardrailViolation as error:
        raise blocked(400, str(error), stage)

    except AgentAccessDenied as error:
        raise blocked(403, str(error), access_control(error))

    except ModelAccessDenied as error:
        raise blocked(403, str(error), "model_policy")

    except ModelGovernanceError as error:
        raise blocked(503, str(error), "model_approval")

    except ModelPolicyUnavailable as error:
        raise blocked(503, str(error), "model_policy")

    except ModelInferenceError as error:
        raise blocked(502, str(error), "model_inference")

    except Exception:
        raise blocked(503, "Governed agent workflow failed", "workflow")

    response = {
        "agent": result["route"],
        "status": result["status"],
        "answer": result["answer"],
        "model": {key: result["model"].get(key) for key in MODEL_FIELDS},
        "controls": (
            BASE_CONTROLS
            + SPECIALIST_CONTROLS.get(result["route"], [])
            + ["guardrails_output"]
        )
    }

    if result.get("data") is not None:
        response["data"] = result["data"]

    return response


@router.get(
    "/session",
    summary="Verified identity and role of the signed-in user"
)
def current_session(context: dict = Depends(require_context)):
    # The frontend takes the role from here, never from browser state.
    return {
        "username": context["username"],
        "role": context["role"]
    }
