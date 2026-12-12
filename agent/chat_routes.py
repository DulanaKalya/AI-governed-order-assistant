import json

from fastapi import APIRouter, Depends, HTTPException
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel, ConfigDict, Field

from agent.agents.specialists import AgentAccessDenied
from agent.agents.workflow import workflow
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
        raise HTTPException(status_code=400, detail=str(error))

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
        "agent": result["route"],
        "status": result["status"],
        "answer": result["answer"],
        "model": {key: result["model"].get(key) for key in MODEL_FIELDS}
    }

    if result.get("data") is not None:
        response["data"] = result["data"]

    return response
