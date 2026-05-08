from typing import Annotated, Any, Optional
from typing_extensions import TypedDict
from langgraph.graph.message import add_messages


class UserContext(TypedDict):
    """
    Holds identity and session info about the current customer.
    This persists across turns in a session.
    """
    verified_email:    Optional[str]   # email confirmed during identity check
    active_order_id:   Optional[str]   # order ID the customer is asking about
    identity_verified: bool            # True only after verify_customer_identity passes


class AgentState(TypedDict):
    """
    The full state object that flows through every node in the LangGraph.
    Every field here can be read and updated by any node.
    """

    # Full conversation history — add_messages ensures new messages
    # are appended rather than replacing the list
    messages: Annotated[list, add_messages]

    # Session identifier — used for persistence and logging
    thread_id: str

    # Customer identity and session context
    user_context: UserContext

    # The intent classified for the current user turn
    # e.g. "faq", "order_status", "return_request", "out_of_scope"
    last_intent: Optional[str]

    # Top chunks returned from ChromaDB for this turn
    retrieval_results: Optional[list[dict]]

    # Output from whichever tool was called this turn
    tool_results: Optional[dict]

    # Structured error info if something went wrong
    error_state: Optional[dict]

    # Set to True if the user's request is outside our scope
    out_of_scope_flag: bool