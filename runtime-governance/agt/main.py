"""ShopEase runtime governance service (Microsoft AGT / ACS).

POST /check evaluates the ACS pre_tool_call intervention point for one tool
operation. Anything other than an explicit "allow" verdict is a denial.
"""

from uuid import uuid4

from agent_control_specification import AgentControl, Decision, HostSession
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field

app = FastAPI(title="ShopEase AGT Runtime Governance")

runtime = AgentControl.from_path("/app/manifest.yaml")


class ToolCheck(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tool: str = Field(min_length=1, max_length=100)
    mode: str = Field(min_length=1, max_length=50)


@app.get("/health")
def health():
    return {"status": "healthy"}


@app.post("/check")
def check(request: ToolCheck):

    try:
        session = HostSession(
            runtime,
            agent_id="shopease-support",
            session_id=str(uuid4())
        )

        evaluation = session.pre_tool_call(
            tool_name=request.tool,
            args={"mode": request.mode}
        )

        verdict = evaluation.verdict

    except Exception:
        # The caller treats a 503 as a denial (fail closed).
        raise HTTPException(503, "Runtime policy evaluation failed")

    return {
        "allow": verdict.decision is Decision.ALLOW,
        "decision": verdict.decision.value,
        "reason": verdict.reason
    }
