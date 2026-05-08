from langchain_core.messages import HumanMessage
from app.agent.state import AgentState, UserContext
from app.agent.nodes import input_normalizer, pii_masker

base_state = AgentState(
    messages=[],
    thread_id="test-001",
    user_context=UserContext(
        verified_email=None,
        active_order_id=None,
        identity_verified=False,
    ),
    last_intent=None,
    retrieval_results=None,
    tool_results=None,
    error_state=None,
    out_of_scope_flag=False,
)

# Test 1 — input normalizer cleans whitespace
state = dict(base_state)
state["messages"] = [HumanMessage(content="  hello   world  ")]
result = input_normalizer(state)
cleaned = result["messages"][-1].content
assert cleaned == "hello world", f"Got: {cleaned}"
print("✅ Input normalizer: whitespace cleaned correctly")

# Test 2 — PII masker catches credit card numbers
state["messages"] = [HumanMessage(content="my card is 4111 1111 1111 1111")]
result = pii_masker(state)
masked = result["messages"][-1].content
assert "[CARD-MASKED]" in masked, f"Got: {masked}"
print("✅ PII masker: credit card masked correctly")

# Test 3 — PII masker catches SSN patterns
state["messages"] = [HumanMessage(content="my SSN is 123-45-6789")]
result = pii_masker(state)
masked = result["messages"][-1].content
assert "[SSN-MASKED]" in masked, f"Got: {masked}"
print("✅ PII masker: SSN masked correctly")

# Test 4 — clean message passes through untouched
state["messages"] = [HumanMessage(content="what is your return policy?")]
result = pii_masker(state)
clean = result["messages"][-1].content
assert clean == "what is your return policy?", f"Got: {clean}"
print("✅ PII masker: clean message passed through untouched")

print()
print("🎉 Nodes 1 and 2 passed all tests!")