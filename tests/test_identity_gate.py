from app.agent.state import AgentState, UserContext
from app.agent.nodes import identity_gate

def make_state(intent, verified=False, email=None, order_id=None) -> AgentState:
    return AgentState(
        messages=[],
        thread_id="test-gate",
        user_context=UserContext(
            verified_email=email,
            active_order_id=order_id,
            identity_verified=verified,
        ),
        last_intent=intent,
        retrieval_results=None,
        tool_results=None,
        error_state=None,
        out_of_scope_flag=False,
    )

print("=" * 50)

print("TEST 1: FAQ intent → gate should pass through (no identity needed)")
result = identity_gate(make_state("faq"))
print(result)
assert result == {}, "❌ FAILED — should return empty dict for no-op"
print("✅ PASSED\n")

print("TEST 2: Order status, already verified → gate should pass through")
result = identity_gate(make_state("order_status", verified=True))
print(result)
assert result == {}, "❌ FAILED — should pass through when already verified"
print("✅ PASSED\n")

print("TEST 3: Order status, NOT verified, no credentials → should ask for identity")
result = identity_gate(make_state("order_status", verified=False))
print(result)
assert result["last_intent"] == "needs_identity_verification", "❌ FAILED"
print("✅ PASSED\n")

print("TEST 4: Order status, correct email + order_id in context → should auto-verify")
result = identity_gate(make_state(
    "order_status",
    verified=False,
    email="alice@example.com",
    order_id="ORD-101",
))
print(result)
assert result["user_context"]["identity_verified"] == True, "❌ FAILED — should be verified"
print("✅ PASSED\n")

print("TEST 5: Order status, WRONG email → should flag mismatch")
result = identity_gate(make_state(
    "order_status",
    verified=False,
    email="hacker@evil.com",
    order_id="ORD-101",
))
print(result)
assert result["last_intent"] == "identity_mismatch", "❌ FAILED — should be mismatch"
assert result["user_context"]["identity_verified"] == False, "❌ FAILED — should not be verified"
print("✅ PASSED\n")

print("TEST 6: Return request, no credentials → should ask for identity")
result = identity_gate(make_state("return_request", verified=False))
print(result)
assert result["last_intent"] == "needs_identity_verification", "❌ FAILED"
print("✅ PASSED\n")

print("TEST 7: Policy intent → gate should pass through (no identity needed)")
result = identity_gate(make_state("policy"))
print(result)
assert result == {}, "❌ FAILED — policy needs no identity"
print("✅ PASSED\n")

print("=" * 50)
print("🎉 All identity gate tests passed!")