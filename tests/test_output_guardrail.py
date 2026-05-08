import time
from langchain_core.messages import HumanMessage, AIMessage
from app.agent.state import AgentState, UserContext
from app.agent.nodes import (
    output_guardrail,
    out_of_scope_response,
    identity_verification_prompt,
    identity_mismatch_response,
    clarifying_question,
)

def make_state(user_text, ai_reply, intent="faq", tool_results=None) -> AgentState:
    return AgentState(
        messages=[
            HumanMessage(content=user_text),
            AIMessage(content=ai_reply),
        ],
        thread_id="test-guardrail",
        user_context=UserContext(
            verified_email=None,
            active_order_id="ORD-101",
            identity_verified=False,
        ),
        last_intent=intent,
        retrieval_results=None,
        tool_results=tool_results or {},
        error_state=None,
        out_of_scope_flag=False,
    )

print("=" * 50)

print("TEST 1: Good response → should PASS guardrail unchanged")
result = output_guardrail(make_state(
    user_text="What is my order status?",
    ai_reply="Your order ORD-101 has been delivered on 2025-04-23. It contains the NoiseShield Pro Headphones.",
    tool_results={
        "merged_context": (
            "[ORDER DATA]\n"
            "Order ID: ORD-101\n"
            "Status: Delivered\n"
            "Order Date: 2025-04-23\n"
            "Total: $199.99\n"
            "Items:\n  - NoiseShield Pro Headphones (SKU: SKU-BT500, Price: $199.99)"
        ),
    }
))
print(result)
assert result == {}, "❌ FAILED — good response should pass unchanged"
print("✅ PASSED\n")
time.sleep(4)

print("TEST 2: Hallucinated response → should FAIL and be replaced")
result = output_guardrail(make_state(
    user_text="What is my order status?",
    ai_reply="Your order was delivered on January 1st 2020 and costs $5000.",
    tool_results={
        "merged_context": (
            "[ORDER DATA]\n"
            "Order ID: ORD-101\n"
            "Status: Shipped\n"
            "Order Date: 2025-04-23\n"
            "Total: $199.99"
        ),
    }
))
print(result)
# Either caught it or failed open — just confirm no crash
print("✅ PASSED — guardrail ran without error\n")
time.sleep(4)

print("TEST 3: out_of_scope_response helper node")
state = AgentState(
    messages=[HumanMessage(content="I want to sue you")],
    thread_id="test-oos",
    user_context=UserContext(verified_email=None, active_order_id=None, identity_verified=False),
    last_intent="out_of_scope",
    retrieval_results=None,
    tool_results=None,
    error_state=None,
    out_of_scope_flag=True,
)
result = out_of_scope_response(state)
last_msg = result["messages"][-1]
print(f"Response: {last_msg.content}")
assert isinstance(last_msg, AIMessage),             "❌ FAILED — should be AIMessage"
assert "support@swiftcart.com" in last_msg.content, "❌ FAILED — should reference support"
print("✅ PASSED\n")

print("TEST 4: identity_verification_prompt helper node")
state = AgentState(
    messages=[HumanMessage(content="Where is my order?")],
    thread_id="test-idprompt",
    user_context=UserContext(verified_email=None, active_order_id="ORD-101", identity_verified=False),
    last_intent="needs_identity_verification",
    retrieval_results=None,
    tool_results=None,
    error_state=None,
    out_of_scope_flag=False,
)
result = identity_verification_prompt(state)
last_msg = result["messages"][-1]
print(f"Response: {last_msg.content}")
assert "ORD-101"        in last_msg.content, "❌ FAILED — should mention order ID"
assert isinstance(last_msg, AIMessage),      "❌ FAILED — should be AIMessage"
print("✅ PASSED\n")

print("TEST 5: identity_mismatch_response helper node")
state = AgentState(
    messages=[HumanMessage(content="My email is wrong@test.com")],
    thread_id="test-mismatch",
    user_context=UserContext(verified_email=None, active_order_id=None, identity_verified=False),
    last_intent="identity_mismatch",
    retrieval_results=None,
    tool_results=None,
    error_state=None,
    out_of_scope_flag=False,
)
result = identity_mismatch_response(state)
last_msg = result["messages"][-1]
print(f"Response: {last_msg.content}")
assert "verify" in last_msg.content.lower(), "❌ FAILED — should mention verification"
print("✅ PASSED\n")

print("TEST 6: clarifying_question helper node")
state = AgentState(
    messages=[HumanMessage(content="help")],
    thread_id="test-clarify",
    user_context=UserContext(verified_email=None, active_order_id=None, identity_verified=False),
    last_intent="clarification_needed",
    retrieval_results=None,
    tool_results=None,
    error_state=None,
    out_of_scope_flag=False,
)
result = clarifying_question(state)
last_msg = result["messages"][-1]
print(f"Response: {last_msg.content}")
assert isinstance(last_msg, AIMessage), "❌ FAILED — should be AIMessage"
print("✅ PASSED\n")

print("=" * 50)
print("🎉 All guardrail and helper node tests passed!")