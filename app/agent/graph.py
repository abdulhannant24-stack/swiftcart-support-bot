from langgraph.graph import StateGraph, END
from app.agent.state import AgentState
from app.agent.nodes import (
    input_normalizer,
    pii_masker,
    scope_classifier,
    identity_gate,
    retriever,
    tool_executor,
    observation_merger,
    response_composer,
    out_of_scope_response,
    identity_verification_prompt,
    identity_mismatch_response,
    order_not_found_response,
    clarifying_question,
)


# ------------------------------------------------------------------ #
#  ROUTING FUNCTIONS
#  These are pure functions that read state and return the next
#  node name as a string. LangGraph uses them as conditional edges.
# ------------------------------------------------------------------ #

def route_after_scope(state: AgentState) -> str:
    """After scope classifier: exit if out of scope, else continue."""
    if state.get("out_of_scope_flag"):
        return "out_of_scope_response"
    return "identity_gate"


def route_after_identity_gate(state: AgentState) -> str:
    """After identity gate: handle all possible outcomes."""
    intent = state.get("last_intent")
    if intent == "needs_identity_verification":
        return "identity_verification_prompt"
    if intent == "identity_mismatch":
        return "identity_mismatch_response"
    if intent == "order_not_found":
        return "order_not_found_response"
    return "route_by_intent"


def route_by_intent(state: AgentState) -> str:
    """
    Core routing: sends each intent to the right node.
    RAG intents → retriever
    Tool intents → tool_executor
    Special intents → helper nodes
    """
    intent = state.get("last_intent", "clarification_needed")

    RAG_INTENTS  = {"faq", "product", "policy", "troubleshooting"}
    TOOL_INTENTS = {"order_status", "return_eligibility",
                    "return_request", "identity_verification"}

    if intent == "greeting":
        return "observation_merger"
    if intent in RAG_INTENTS:
        return "retriever"
    if intent in TOOL_INTENTS:
        return "tool_executor"
    return "clarifying_question"


# ------------------------------------------------------------------ #
#  GRAPH BUILDER
# ------------------------------------------------------------------ #

def build_graph():
    """
    Constructs and compiles the LangGraph agent.
    Returns a compiled graph ready to invoke.
    """
    graph = StateGraph(AgentState)

    # ── Register all nodes ────────────────────────────────────────
    graph.add_node("input_normalizer",          input_normalizer)
    graph.add_node("pii_masker",                pii_masker)
    graph.add_node("scope_classifier",          scope_classifier)
    graph.add_node("identity_gate",             identity_gate)
    graph.add_node("route_by_intent",           lambda s: {})  # passthrough router
    graph.add_node("retriever",                 retriever)
    graph.add_node("tool_executor",             tool_executor)
    graph.add_node("observation_merger",        observation_merger)
    graph.add_node("response_composer",         response_composer)
    graph.add_node("out_of_scope_response",     out_of_scope_response)
    graph.add_node("identity_verification_prompt", identity_verification_prompt)
    graph.add_node("identity_mismatch_response",   identity_mismatch_response)
    graph.add_node("clarifying_question",          clarifying_question)
    graph.add_node("order_not_found_response", order_not_found_response)
    # ── Entry point ───────────────────────────────────────────────
    graph.set_entry_point("input_normalizer")

    # ── Linear preprocessing chain ────────────────────────────────
    graph.add_edge("input_normalizer", "pii_masker")
    graph.add_edge("pii_masker",       "scope_classifier")

    # ── Conditional: scope check ──────────────────────────────────
    graph.add_conditional_edges(
            "scope_classifier",
            route_after_scope,
            {
                "out_of_scope_response": "out_of_scope_response",
                "identity_gate":         "identity_gate",
            }
        )

    # ── Conditional: identity gate ────────────────────────────────
    graph.add_conditional_edges(
        "identity_gate",
        route_after_identity_gate,
        {
            "identity_verification_prompt": "identity_verification_prompt",
            "identity_mismatch_response":   "identity_mismatch_response",
            "order_not_found_response":     "order_not_found_response",
            "route_by_intent":              "route_by_intent",
        }
    )

    # ── Conditional: route by intent ─────────────────────────────
    graph.add_conditional_edges(
    "route_by_intent",
    route_by_intent,
    {
        "observation_merger":  "observation_merger",
        "retriever":           "retriever",
        "tool_executor":       "tool_executor",
        "clarifying_question": "clarifying_question",
    }
    )

    # ── After retriever or tool_executor → merge → compose ────────
    graph.add_edge("retriever",     "observation_merger")
    graph.add_edge("tool_executor", "observation_merger")

    graph.add_edge("observation_merger", "response_composer")
    graph.add_edge("response_composer", END)

    # ── Terminal nodes → END ──────────────────────────────────────
    graph.add_edge("out_of_scope_response",        END)
    graph.add_edge("identity_verification_prompt", END)
    graph.add_edge("identity_mismatch_response",   END)
    graph.add_edge("clarifying_question",          END)
    graph.add_edge("order_not_found_response", END)
    return graph.compile()


# ------------------------------------------------------------------ #
#  COMPILED GRAPH SINGLETON
#  Import this in other modules: from app.agent.graph import agent
# ------------------------------------------------------------------ #
agent = build_graph()