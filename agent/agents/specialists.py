"""Specialist agents.

Every operation is authorized by OPA first. Specialists answer from
templates: raw database records are never sent to the LLM. Refunds and
purges are authorization-only demonstrations: nothing is changed.
"""

import re

from agent.agents.state import AgentState
from agent.data_governance import DataAccessDenied, get_governed_order
from agent.policy_client import authorize_tool

ORDER_ID_PATTERN = re.compile(r"\border\s*(?:id|number|no\.?)?\s*#?\s*(\d+)", re.I)


class AgentAccessDenied(Exception):
    pass


def require_permission(state, action):

    decision = authorize_tool(
        state["role"],
        state["spiffe_id"],
        action
    )

    if not isinstance(decision, dict) or decision.get("allow") is not True:
        raise AgentAccessDenied(f"Access denied for action: {action}")


def extract_order_id(message):

    match = ORDER_ID_PATTERN.search(message)

    return int(match.group(1)) if match else None


def authorize_route(state: AgentState):

    route = state["route"]

    # "unsupported" performs no operation, so it needs no permission.
    if route != "unsupported":
        require_permission(state, f"route:{route}")

    return {}


def order_agent(state: AgentState):

    require_permission(state, "get_order")

    order_id = extract_order_id(state["message"])

    if order_id is None:
        return {
            "status": "needs_information",
            "answer": "Please provide the order number, for example: order 1."
        }

    try:
        order = get_governed_order(
            order_id=order_id,
            role=state["role"],
            spiffe_id=state["spiffe_id"]
        )

    except DataAccessDenied as error:
        raise AgentAccessDenied(str(error)) from error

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

    order_id = extract_order_id(state["message"])
    target = f" for order {order_id}" if order_id else ""

    return {
        "status": "approval_required",
        "data": {"order_id": order_id},
        "answer": (
            f"Refund authorization granted{target}. Additional approval is "
            "required. No refund has been issued."
        )
    }


def admin_agent(state: AgentState):

    require_permission(state, "purge_customer_data")

    return {
        "status": "approval_required",
        "answer": (
            "Administrative authorization granted. "
            "No customer records have been deleted."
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
