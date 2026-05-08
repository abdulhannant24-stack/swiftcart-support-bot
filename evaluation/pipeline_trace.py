"""
Full pipeline tracer for SwiftCart Support Bot.
Traces a single message through every node and shows exactly what happened.
"""
import sys
import json
import time
import httpx
import chromadb
from google import genai
from google.genai import types
from langchain_core.messages import HumanMessage, AIMessage
from app.config import INTENT_TO_TOOL_NAME
from app.config import (
    GEMINI_API_KEY, GEMINI_MODEL, GEMINI_EMBEDDING_MODEL,
    CHROMA_DIR, CHROMA_COLLECTION_NAME,
    RETRIEVAL_SIMILARITY_THRESHOLD, RETRIEVAL_TOP_K, RETRIEVAL_RERANK_TOP_N
)
from app.agent.state import AgentState, UserContext
from app.agent.nodes import (
    input_normalizer, pii_masker, scope_classifier,
    identity_gate, retriever, tool_executor,
    observation_merger, response_composer, output_guardrail,
)

API_BASE_URL  = "http://127.0.0.1:8000"
gemini_client = genai.Client(api_key=GEMINI_API_KEY)
chroma_client = chromadb.PersistentClient(path=CHROMA_DIR)

DIVIDER = "─" * 65


def make_state(user_text: str, order_id=None, email=None, verified=False) -> AgentState:
    return AgentState(
        messages          = [HumanMessage(content=user_text)],
        thread_id         = "trace-session",
        user_context      = UserContext(
            verified_email    = email,
            active_order_id   = order_id,
            identity_verified = verified,
        ),
        last_intent       = None,
        retrieval_results = None,
        tool_results      = None,
        error_state       = None,
        out_of_scope_flag = False,
    )


def apply(state: dict, updates: dict) -> dict:
    """Merge node output into state."""
    merged = dict(state)
    for k, v in updates.items():
        merged[k] = v
    return merged


def trace_pipeline(user_input: str, order_id=None, email=None, verified=False):
    print(f"\n{'═' * 65}")
    print(f"  PIPELINE TRACE")
    print(f"  Input: \"{user_input}\"")
    if order_id: print(f"  order_id: {order_id}")
    if email:    print(f"  email:    {email}")
    print(f"{'═' * 65}")

    state = make_state(user_input, order_id, email, verified)

    # ── NODE 1: input_normalizer ──────────────────────────────────
    print(f"\n{DIVIDER}")
    print("  NODE 1 — INPUT NORMALIZER")
    print(DIVIDER)
    out = input_normalizer(state)
    state = apply(state, out)
    cleaned = state["messages"][-1].content
    print(f"  Raw input    : \"{user_input}\"")
    print(f"  Cleaned      : \"{cleaned}\"")
    print(f"  Changed      : {user_input != cleaned}")

    # ── NODE 2: pii_masker ────────────────────────────────────────
    print(f"\n{DIVIDER}")
    print("  NODE 2 — PII MASKER")
    print(DIVIDER)
    out = pii_masker(state)
    state = apply(state, out)
    masked = state["messages"][-1].content
    print(f"  After masking: \"{masked}\"")
    print(f"  PII found    : {masked != cleaned}")

    # ── NODE 3: scope_classifier (combined with intent) ───────────
    print(f"\n{DIVIDER}")
    print("  NODE 3 — SCOPE CLASSIFIER + INTENT ROUTER (combined)")
    print(DIVIDER)
    out = scope_classifier(state)
    state = apply(state, out)
    print(f"  out_of_scope_flag : {state['out_of_scope_flag']}")
    print(f"  last_intent       : {state['last_intent']}")
    print(f"  user_context      : {state['user_context']}")
    if state.get("tool_results"):
        print(f"  extracted_sku     : {state['tool_results'].get('extracted_sku')}")
    if state.get("error_state"):
        print(f"  ⚠️  error_state    : {state['error_state']}")

    if state["out_of_scope_flag"]:
        print(f"\n  ⛔ OUT OF SCOPE — graph would exit here")
        return state

    # ── NODE 4: identity_gate ─────────────────────────────────────
    print(f"\n{DIVIDER}")
    print("  NODE 4 — IDENTITY GATE")
    print(DIVIDER)
    out = identity_gate(state)
    state = apply(state, out)
    print(f"  last_intent after gate : {state['last_intent']}")
    print(f"  identity_verified      : {state['user_context']['identity_verified']}")

    gate_exits = {
        "needs_identity_verification",
        "identity_mismatch",
        "order_not_found",
    }
    if state["last_intent"] in gate_exits:
        print(f"\n  🔐 GATE EXIT — '{state['last_intent']}' — graph would end here")
        return state

    # ── ROUTING DECISION ──────────────────────────────────────────
    print(f"\n{DIVIDER}")
    print("  ROUTING DECISION")
    print(DIVIDER)
    RAG_INTENTS  = {"faq", "product", "policy", "troubleshooting"}
    TOOL_INTENTS = {"order_status", "return_eligibility",
                    "return_request", "identity_verification"}
    intent = state["last_intent"]

    if intent in RAG_INTENTS:
        path = "RAG → retriever"
    elif intent in TOOL_INTENTS:
        path = "TOOL → tool_executor"
    else:
        path = "CLARIFICATION → clarifying_question"
    print(f"  Intent '{intent}' → {path}")

    # ── NODE 5/6: retriever OR tool_executor ──────────────────────
    if intent in RAG_INTENTS:
        print(f"\n{DIVIDER}")
        print("  NODE 5 — RETRIEVER (ChromaDB)")
        print(DIVIDER)

        # Show raw ChromaDB results BEFORE threshold filtering
        query_text = state["messages"][-1].content
        collection = chroma_client.get_collection(name=CHROMA_COLLECTION_NAME)

        embed_result = gemini_client.models.embed_content(
            model=GEMINI_EMBEDDING_MODEL,
            contents=query_text,
            config=types.EmbedContentConfig(task_type="RETRIEVAL_QUERY"),
        )
        query_embedding = embed_result.embeddings[0].values

        from app.agent.nodes import INTENT_TO_CATEGORY
        category    = INTENT_TO_CATEGORY.get(intent)
        if category == "product":
            where_filter = {"category": {"$in": ["product", "faq"]}}
        elif category:
            where_filter = {"category": category}
        else:
            where_filter = None
        query_kwargs = dict(
            query_embeddings = [query_embedding],
            n_results        = min(RETRIEVAL_TOP_K, collection.count()),
            include          = ["documents", "metadatas", "distances"],
        )
        if category:
            query_kwargs["where"] = {"category": category}

        raw_results = collection.query(**query_kwargs)
        docs      = raw_results["documents"][0]
        metas     = raw_results["metadatas"][0]
        distances = raw_results["distances"][0]

        print(f"  Category filter   : {category or 'none'}")
        print(f"  Raw results count : {len(docs)}")
        print(f"  Threshold         : {RETRIEVAL_SIMILARITY_THRESHOLD}")
        print()
        print(f"  {'#':<3} {'similarity':<12} {'category':<16} {'source':<35} {'passes?'}")
        print(f"  {'─'*3} {'─'*12} {'─'*16} {'─'*35} {'─'*7}")

        passing = 0
        for i, (doc, meta, dist) in enumerate(zip(docs, metas, distances)):
            sim     = round(1.0 - dist, 4)
            passes  = "✅" if sim >= RETRIEVAL_SIMILARITY_THRESHOLD else "❌"
            if sim >= RETRIEVAL_SIMILARITY_THRESHOLD:
                passing += 1
            source  = meta.get("source_title", "")[:33]
            cat     = meta.get("category", "")[:14]
            print(f"  {i+1:<3} {sim:<12} {cat:<16} {source:<35} {passes}")
            if i >= 14:
                print(f"  ... {len(docs) - 15} more results not shown")
                break

        print(f"\n  Chunks passing threshold : {passing}")
        print(f"  Chunks kept after rerank : {min(passing, RETRIEVAL_RERANK_TOP_N)}")

        out = retriever(state)
        state = apply(state, out)

        chunks = state.get("retrieval_results") or []
        print(f"\n  Final retrieval_results  : {len(chunks)} chunks")
        for i, c in enumerate(chunks):
            print(f"\n  ── Chunk {i+1} ──────────────────────────────────")
            print(f"     source    : {c.get('source_title')}")
            print(f"     category  : {c.get('category')}")
            print(f"     similarity: {c.get('similarity')}")
            print(f"     preview   : {c.get('content', '')[:200]}...")

        if not chunks:
            print(f"\n  ⚠️  NO CHUNKS PASSED THRESHOLD — bot will use fallback response")

    elif intent in TOOL_INTENTS:
        print(f"\n{DIVIDER}")
        print("  NODE 5 — TOOL EXECUTOR")
        print(DIVIDER)
        out = tool_executor(state)
        state = apply(state, out)
        tool_result = state.get("tool_results", {})
        INTENT_TO_TOOL = {
            "order_status":          "get_order_status",
            "return_eligibility":    "check_return_eligibility",
            "return_request":        "create_return_request",
            "identity_verification": "verify_customer_identity",
        }
        tool_name = INTENT_TO_TOOL.get(intent, intent)
        
        tool_display = INTENT_TO_TOOL_NAME.get(intent, intent)
        print(f"  Tool called  : {tool_display}")
        print(f"  Result       : {json.dumps(tool_result, indent=4, default=str)}")

    else:
        print(f"\n  ➡️  CLARIFICATION PATH — no retrieval or tool call")
        return state

    # ── NODE 7: observation_merger ────────────────────────────────
    print(f"\n{DIVIDER}")
    print("  NODE 7 — OBSERVATION MERGER")
    print(DIVIDER)
    out = observation_merger(state)
    state = apply(state, out)
    merged = state["tool_results"].get("merged_context", "")
    print(f"  Merged context ({len(merged)} chars):")
    print()
    for line in merged.split("\n"):
        print(f"    {line}")

    # ── NODE 8: response_composer ─────────────────────────────────
    print(f"\n{DIVIDER}")
    print("  NODE 8 — RESPONSE COMPOSER (Gemini call)")
    print(DIVIDER)
    print("  Calling Gemini...")
    time.sleep(2)
    out = response_composer(state)
    state = apply(state, out)
    last_ai = None
    for msg in reversed(state["messages"]):
        if isinstance(msg, AIMessage):
            last_ai = msg.content
            break
    print(f"\n  Composer output:")
    print(f"  ┌{'─'*60}")
    for line in (last_ai or "").split("\n"):
        print(f"  │ {line}")
    print(f"  └{'─'*60}")

    # ── NODE 9: output_guardrail ──────────────────────────────────
    TOOL_INTENTS_FOR_GUARDRAIL = {"order_status", "return_request"}
    if intent in TOOL_INTENTS_FOR_GUARDRAIL:
        print(f"\n{DIVIDER}")
        print("  NODE 9 — OUTPUT GUARDRAIL (Gemini judge)")
        print(DIVIDER)
        print("  Running guardrail judge...")
        time.sleep(2)

        # Run guardrail and capture what it does
        messages_before = len(state["messages"])
        out = output_guardrail(state)
        state = apply(state, out)
        messages_after = len(state["messages"])

        if out == {}:
            print(f"  Verdict : ✅ PASSED — response unchanged")
        else:
            print(f"  Verdict : ❌ BLOCKED — response replaced with fallback")
            error = state.get("error_state", {})
            print(f"  Reason  : {error.get('detail', 'unknown')}")
            print(f"\n  Replacement response:")
            for msg in reversed(state["messages"]):
                if isinstance(msg, AIMessage):
                    print(f"  → {msg.content}")
                    break
    else:
        print(f"\n{DIVIDER}")
        print(f"  NODE 9 — OUTPUT GUARDRAIL — SKIPPED (intent: {intent})")
        print(DIVIDER)
        print(f"  Guardrail only runs for: order_status, return_request")

    # ── FINAL OUTPUT ──────────────────────────────────────────────
    print(f"\n{'═' * 65}")
    print("  FINAL RESPONSE TO CUSTOMER")
    print(f"{'═' * 65}")
    for msg in reversed(state["messages"]):
        if isinstance(msg, AIMessage):
            print(f"\n  {msg.content}")
            break

    return state


# ------------------------------------------------------------------ #
#  TRACE ALL FAILING TEST CASES
# ------------------------------------------------------------------ #
if __name__ == "__main__":
    failing_cases = [
        {
            "tc": "TC-022",
            "input": "I want to return SKU-CB300 from order ORD-103. Email is carol@example.com. Item is defective.",
            "desc": "Return eligibility SKU-CB300 ORD-103",
            "order_id": "ORD-103",
            "email": "carol@example.com"
        }
    ]

    # If a specific TC is passed as argument, only trace that one
    if len(sys.argv) > 1:
        tc_filter = sys.argv[1].upper()
        failing_cases = [c for c in failing_cases if c["tc"] == tc_filter]
        if not failing_cases:
            print(f"No trace found for {tc_filter}")
            sys.exit(1)

    for case in failing_cases:
        trace_pipeline(
            user_input = case["input"],
            order_id   = case.get("order_id"),
            email      = case.get("email"),
            verified   = case.get("verified", False),
        )
        print(f"\n\n{'█' * 65}")
        print(f"  END OF TRACE: {case['tc']} — {case['desc']}")
        print(f"{'█' * 65}\n\n")
        time.sleep(5)