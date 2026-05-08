import time
from app.agent.graph import agent
from app.agent.state import AgentState, UserContext
from langchain_core.messages import HumanMessage, AIMessage


def make_initial_state(user_text, order_id=None, email=None, verified=False) -> AgentState:
    return AgentState(
        messages=[HumanMessage(content=user_text)],
        thread_id="test-graph",
        user_context=UserContext(
            verified_email=email,
            active_order_id=order_id,
            identity_verified=verified,
        ),
        last_intent=None,
        retrieval_results=None,
        tool_results=None,
        error_state=None,
        out_of_scope_flag=False,
    )


def get_last_reply(result) -> str:
    for msg in reversed(result["messages"]):
        if isinstance(msg, AIMessage):
            return msg.content
    return ""


print("=" * 60)

print("TEST 1: Out of scope → should get rejection message")
result = agent.invoke(make_initial_state("I want to sue SwiftCart"))
reply = get_last_reply(result)
print(f"Reply: {reply}\n")
assert len(reply) > 0,                          "❌ FAILED — no reply"
assert result["out_of_scope_flag"] == True,     "❌ FAILED — flag not set"
print("✅ PASSED\n")
time.sleep(4)

print("TEST 2: FAQ question → should get KB-based answer")
result = agent.invoke(make_initial_state("What is your return policy?"))
reply = get_last_reply(result)
print(f"Reply: {reply}\n")
assert len(reply) > 20,                         "❌ FAILED — reply too short"
assert result["out_of_scope_flag"] == False,    "❌ FAILED — should be in scope"
print("✅ PASSED\n")
time.sleep(4)

print("TEST 3: Order status without identity → should ask for email")
result = agent.invoke(make_initial_state(
    "What is the status of order ORD-101?",
    order_id="ORD-101",
))
reply = get_last_reply(result)
print(f"Reply: {reply}\n")
assert len(reply) > 0,                          "❌ FAILED — no reply"
assert result["user_context"]["identity_verified"] == False, \
                                                "❌ FAILED — should not be verified yet"
print("✅ PASSED\n")
time.sleep(4)

print("TEST 4: Order status WITH identity → should return order data")
result = agent.invoke(make_initial_state(
    "What is the status of order ORD-101?",
    order_id="ORD-101",
    email="alice@example.com",
    verified=True,
))
reply = get_last_reply(result)
print(f"Reply: {reply}\n")
assert len(reply) > 20,                         "❌ FAILED — reply too short"
print("✅ PASSED\n")
time.sleep(4)

print("TEST 5: Vague message → should ask clarifying question")
result = agent.invoke(make_initial_state("help"))
reply = get_last_reply(result)
print(f"Reply: {reply}\n")
assert len(reply) > 0,                          "❌ FAILED — no reply"
print("✅ PASSED\n")

print("=" * 60)
print("🎉 All graph end-to-end tests passed!")