from langgraph.graph import END, START, StateGraph

from agent.agents.state import AgentState
from agent.agents.specialists import (
    admin_agent,
    authorize_route,
    billing_agent,
    order_agent,
    unsupported_agent
)
from agent.agents.supervisor import supervisor_agent

SPECIALISTS = {
    "order_agent": order_agent,
    "billing_agent": billing_agent,
    "admin_agent": admin_agent,
    "unsupported": unsupported_agent
}


def select_route(state: AgentState):

    return state["route"]


def build_workflow():
    """Bounded graph: supervisor -> route authorization -> one specialist.

    There are no cycles, so a request can never loop between agents.
    """

    graph = StateGraph(AgentState)

    graph.add_node("supervisor", supervisor_agent)
    graph.add_node("authorize_route", authorize_route)

    for name, node in SPECIALISTS.items():
        graph.add_node(name, node)
        graph.add_edge(name, END)

    graph.add_edge(START, "supervisor")
    graph.add_edge("supervisor", "authorize_route")
    graph.add_conditional_edges(
        "authorize_route",
        select_route,
        {name: name for name in SPECIALISTS}
    )

    return graph.compile()


workflow = build_workflow()
