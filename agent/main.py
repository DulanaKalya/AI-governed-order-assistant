
from fastapi import FastAPI, Depends, HTTPException
from agent.auth import get_current_user
from agent.workload_identity import get_workload_identity
from pydantic import BaseModel, ConfigDict
from agent.policy_client import authorize_tool
from agent.data_governance import (
    get_governed_order,
    DataAccessDenied
)
from agent.model_routes import router as model_router
from agent.chat_routes import router as chat_router
from agent.approval_routes import router as approval_router
from agent.operations_routes import router as operations_router
from agent.audit_middleware import governance_audit_middleware

app = FastAPI(
    title="ShopEase AI Agent",
    version="1.0.0"
)

app.include_router(model_router)
app.include_router(chat_router)
app.include_router(approval_router)
app.include_router(operations_router)

app.middleware("http")(governance_audit_middleware)


@app.get("/health")
def health():
    return {"status": "healthy"}


@app.get("/me")
def me(user: dict = Depends(get_current_user)):
    return user


@app.get("/identity")
def identity(user: dict = Depends(get_current_user)):

    try:
        spiffe_id = get_workload_identity()

    except Exception:
        raise HTTPException(
            status_code=503,
            detail="Workload identity unavailable"
        )

    return {
        "human_identity": user,
        "workload_identity": {
            "spiffe_id": spiffe_id
        }
    }


class AuthorizationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tool: str


@app.post("/authorize")
def authorize(
    request: AuthorizationRequest,
    user: dict = Depends(get_current_user)
):

    roles = user["roles"]

    if "admin" in roles:
        role = "admin"

    elif "support-rep" in roles:
        role = "support-rep"

    else:
        raise HTTPException(
            status_code=403,
            detail="No authorized ShopEase role"
        )

    try:
        spiffe_id = get_workload_identity()

        decision = authorize_tool(
            role=role,
            spiffe_id=spiffe_id,
            tool=request.tool
        )

    except Exception:
        raise HTTPException(
            status_code=503,
            detail="Governance service unavailable"
        )

    if decision["allow"] is not True:
        raise HTTPException(
            status_code=403,
            detail={
                "allow": False,
                "reason": decision["reason"]
            }
        )

    return {
        "username": user["username"],
        "role": role,
        "spiffe_id": spiffe_id,
        "tool": request.tool,
        "decision": decision
    }


@app.get("/orders/{order_id}")
def get_order(
    order_id: int,
    user: dict = Depends(get_current_user)
):

    roles = user["roles"]

    if "admin" in roles:
        role = "admin"

    elif "support-rep" in roles:
        role = "support-rep"

    else:
        raise HTTPException(
            status_code=403,
            detail="Unauthorized role"
        )

    try:
        spiffe_id = get_workload_identity()

        tool_decision = authorize_tool(
            role=role,
            spiffe_id=spiffe_id,
            tool="get_order"
        )

        if not tool_decision["allow"]:
            raise DataAccessDenied(
                "Order tool access denied"
            )

        order = get_governed_order(
            order_id=order_id,
            role=role,
            spiffe_id=spiffe_id
        )

    except DataAccessDenied:
        raise HTTPException(
            status_code=403,
            detail="Access denied by governance policy"
        )

    except Exception:
        raise HTTPException(
            status_code=503,
            detail="Data governance service unavailable"
        )

    if order is None:
        raise HTTPException(
            status_code=404,
            detail="Order not found"
        )

    return order
