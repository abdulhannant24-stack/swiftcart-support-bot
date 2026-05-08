import time
from langchain_core.messages import HumanMessage
from app.agent.state import AgentState, UserContext
from app.agent.nodes import intent_router

def make_state(user_text: str, order_id=None, email=None) -> AgentState:
    return AgentState(
        messages=[HumanMessage(content=user_text)],
        thread_id="test-intent",
        user_context=UserContext(
            verified_email=email,
            active_order_id=order_id,
            identity_verified=False,
        ),
        last_intent=None,
        retrieval_results=None,
        tool_results=None,
        error_state=None,
        out_of_scope_flag=False,
    )

print("=" * 50)

print("TEST 1: Order status intent + order ID extraction")
result = intent_router(make_state("What is the status of my order ORD-101?"))
print(result)
assert result["last_intent"] == "order_status",                         "❌ FAILED — wrong intent"
assert result["user_context"]["active_order_id"] == "ORD-101",          "❌ FAILED — order_id not extracted"
print("✅ PASSED\n")
time.sleep(3)

print("TEST 2: FAQ intent")
result = intent_router(make_state("Do you offer free shipping?"))
print(result)
assert result["last_intent"] in ["faq", "policy"],                      "❌ FAILED — wrong intent"
print("✅ PASSED\n")
time.sleep(3)

print("TEST 3: Return eligibility intent + SKU extraction")
result = intent_router(make_state("Can I return SKU-BT500 from order ORD-101?"))
print(result)
assert result["last_intent"] == "return_eligibility",                   "❌ FAILED — wrong intent"
print("✅ PASSED\n")
time.sleep(3)

print("TEST 4: Return request intent")
result = intent_router(make_state("I want to submit a return for my headphones"))
print(result)
assert result["last_intent"] == "return_request",                       "❌ FAILED — wrong intent"
print("✅ PASSED\n")
time.sleep(3)

print("TEST 5: Troubleshooting intent")
result = intent_router(make_state("My keyboard is not connecting to my laptop"))
print(result)
assert result["last_intent"] == "troubleshooting",                      "❌ FAILED — wrong intent"
print("✅ PASSED\n")
time.sleep(3)

print("TEST 6: Identity verification intent + email extraction")
result = intent_router(make_state("My email is alice@example.com for order ORD-101"))
print(result)
assert result["last_intent"] == "identity_verification",                "❌ FAILED — wrong intent"
assert result["user_context"]["verified_email"] == "alice@example.com", "❌ FAILED — email not extracted"
print("✅ PASSED\n")
time.sleep(3)

print("TEST 7: Vague message → clarification needed")
result = intent_router(make_state("help"))
print(result)
assert result["last_intent"] == "clarification_needed",                 "❌ FAILED — wrong intent"
print("✅ PASSED\n")

print("=" * 50)
print("🎉 All intent router tests passed!")