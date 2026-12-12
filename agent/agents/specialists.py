"""Specialist agents.

Every operation passes the kill switch, OPA (who may act) and AGT (how the
tool may run). Specialists answer from templates: raw database records are
never sent to the LLM. Refunds and purges only create pending approval
requests for independent human review; nothing is executed.
"""

import re

from agent.agents.state import AgentState
from agent.agt_client import check_agt
from agent.approvals import create_approval
from agent.data_governance import DataAccessDenied, get_governed_order
from agent.db import fetch_one
from agent.operations import require_agent_enabled
from agent.policy_client import authorize_tool

ORDER_ID_PATTERN = re.compile(
    r"\border\s*(?:id|number|no\.?)?\s*[:#]?\s*(\d+)\b", re.I
)


class AgentAccessDenied(Exception):

    def __init__(self, message, action=None):
        super().__init__(message)
        self.action = action


def require_permission(state, action):

    require_agent_enabled()

    decision = authorize_tool(
        state["role"],
        state["spiffe_id"],
        action
    )

    if not isinstance(decision, dict) or decision.get("allow") is not True:
        raise AgentAccessDenied(f"Access denied for action: {action}", action)


def extract_order_ids(message):

    return {int(order_id) for order_id in ORDER_ID_PATTERN.findall(message)}


def extract_order_id(message):

    order_ids = extract_order_ids(message)

    return order_ids.pop() if len(order_ids) == 1 else None


def authorize_route(state: AgentState):

    route = state["route"]

    # "unsupported" performs no operation, so it needs no permission.
    if route != "unsupported":
        require_permission(state, f"route:{route}")

    return {}


def order_agent(state: AgentState):

    require_permission(state, "get_order")
    check_agt("get_order", "read")

    order_id = extract_order_id(state["message"])

    if order_id is None:
        return {
            "status": "clarification_required",
            "answer": "Please provide a single order number, for example: order 1."
        }

    try:
        order = get_governed_order(
            order_id=order_id,
            role=state["role"],
            spiffe_id=state["spiffe_id"]
        )

    except DataAccessDenied as error:
        raise AgentAccessDenied(str(error), "data_access") from error

    if order is None:
        return {
            "status": "not_found",
            "answer": f"Order {order_id} was not found."
        }

    return {
        "status": "completed",
        "data": order,
        "answer": (
            f"Order {order['order_id']} ({order['product']}) has status "
            f"{order['status']}. Customer PII is masked according to the "
            "data governance policy."
        )
    }


def billing_agent(state: AgentState):

    require_permission(state, "issue_refund")
    check_agt("issue_refund", "request")

    order_id = extract_order_id(state["message"])

    if order_id is None:
        return {
            "status": "clarification_required",
            "answer": "Please provide a single order ID."
        }

    if fetch_one(
        "SELECT 1 AS found FROM orders WHERE order_id = :order_id",
        {"order_id": order_id}
    ) is None:
        return {
            "status": "not_found",
            "answer": f"Order {order_id} was not found."
        }

    approval = create_approval("issue_refund", state["username"], order_id)

    return {
        "status": "approval_required",
        "data": approval,
        "answer": (
            f"Refund request for order {order_id} submitted for review. "
            "No refund has been issued."
        )
    }


def admin_agent(state: AgentState):

    require_permission(state, "purge_customer_data")
    check_agt("purge_customer_data", "request")

    approval = create_approval("purge_customer_data", state["username"])

    return {
        "status": "approval_required",
        "data": approval,
        "answer": (
            "Administrative request submitted for review by another "
            "administrator. No customer records have been deleted."
        )
    }


def unsupported_agent(state: AgentState):

    return {
        "status": "unsupported",
        "answer": (
            "I can only help with ShopEase orders, billing and authorized "
            "administrative requests."
        )
    }
