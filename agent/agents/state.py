from typing import Any, TypedDict


class AgentState(TypedDict, total=False):
    """Shared LangGraph state.

    username, role and spiffe_id come from the verified Keycloak token and
    SPIRE workload identity, never from the request body.
    """

    message: str
    username: str
    role: str
    spiffe_id: str
    route: str
    model: dict[str, Any]
    answer: str
    data: Any
    status: str
