import time
from langchain_core.messages import HumanMessage
from app.agent.state import AgentState, UserContext
from app.agent.nodes import response_composer

def make_state(user_text, intent, tool_results=None) -> AgentState:
    return AgentState(
        messages=[HumanMessage(content=user_text)],
        thread_id="test-composer",
        user_context=UserContext(
            verified_email=None,
            active_order_id=None,
            identity_verified=False,
        ),
        last_intent=intent,
        retrieval_results=None,
        tool_results=tool_results,
        error_state=None,
        out_of_scope_flag=False,
    )

print("=" * 50)

print("TEST 1: Order status response")
result = response_composer(make_state(
    user_text="Where is my order ORD-101?",
    intent="order_status",
    tool_results={
        "merged_context": (
            "[ORDER DATA]\n"
            "Status: Delivered\n"
            "Order Date: 2025-04-23\n"
            "Total: $199.99\n"
            "Items:\n  - NoiseShield Pro Headphones (SKU: SKU-BT500, Price: $199.99)"
        )
    }
))
from langchain_core.messages import AIMessage
last_msg = result["messages"][-1]
print(f"Response:\n{last_msg.content}\n")
assert isinstance(last_msg, AIMessage),       "❌ FAILED — last message should be AIMessage"
assert len(last_msg.content) > 20,            "❌ FAILED — response too short"
assert "Delivered" in last_msg.content or "delivered" in last_msg.content.lower(), \
                                              "❌ FAILED — should mention delivery status"
print("✅ PASSED\n")
time.sleep(4)

print("TEST 2: Return created response — must include RMA number")
result = response_composer(make_state(
    user_text="Please create a return for my headphones.",
    intent="return_request",
    tool_results={
        "merged_context": (
            "[RETURN REQUEST CREATED]\n"
            "RMA Number: RMA-ABCD1234\n"
            "Label Status: Generated"
        )
    }
))
last_msg = result["messages"][-1]
print(f"Response:\n{last_msg.content}\n")
assert "RMA-ABCD1234" in last_msg.content,    "❌ FAILED — RMA number must appear in response"
print("✅ PASSED\n")
time.sleep(4)

print("TEST 3: Policy question from KB chunks")
result = response_composer(make_state(
    user_text="What is your return policy?",
    intent="policy",
    tool_results={
        "merged_context": (
            "[KNOWLEDGE BASE CONTEXT]\n"
            "[KB Chunk 1 | Return & refund policy | category: policy | similarity: 0.92]\n"
            "Items must be returned within 30 days of delivery. "
            "Items must be unused and in original packaging."
        )
    }
))
last_msg = result["messages"][-1]
print(f"Response:\n{last_msg.content}\n")
assert len(last_msg.content) > 20,            "❌ FAILED — response too short"
print("✅ PASSED\n")
time.sleep(4)

print("TEST 4: Tool error → response should suggest contacting support")
result = response_composer(make_state(
    user_text="What is my order status?",
    intent="order_status",
    tool_results={
        "merged_context": "[TOOL ERROR]\nOrder not found."
    }
))
last_msg = result["messages"][-1]
print(f"Response:\n{last_msg.content}\n")
assert len(last_msg.content) > 20,            "❌ FAILED — response too short"
print("✅ PASSED\n")

print("=" * 50)
print("🎉 All response composer tests passed!")