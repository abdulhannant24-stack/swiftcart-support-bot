from app.agent.state import AgentState, UserContext
from app.agent.nodes import tool_executor
from app.database import get_connection
from langchain_core.messages import HumanMessage

def make_state(intent, order_id=None, email=None, sku=None, verified=True, message="test") -> AgentState:
    return AgentState(
        messages=[HumanMessage(content=message)],
        thread_id="test-tool-exec",
        user_context=UserContext(
            verified_email=email,
            active_order_id=order_id,
            identity_verified=verified,
        ),
        last_intent=intent,
        retrieval_results=None,
        tool_results={"extracted_sku": sku} if sku else None,
        error_state=None,
        out_of_scope_flag=False,
    )

def cleanup_returns():
    conn = get_connection()
    conn.execute("DELETE FROM returns")
    conn.commit()
    conn.close()

cleanup_returns()

print("=" * 50)

print("TEST 1: order_status with valid credentials")
result = tool_executor(make_state(
    "order_status",
    order_id="ORD-101",
    email="alice@example.com",
))
print(result)
assert "error" not in result["tool_results"],           "❌ FAILED — got error"
assert result["tool_results"]["status"] == "Delivered", "❌ FAILED — wrong status"
print("✅ PASSED\n")

print("TEST 2: order_status with wrong email → error")
result = tool_executor(make_state(
    "order_status",
    order_id="ORD-101",
    email="wrong@email.com",
))
print(result)
assert "error" in result["tool_results"],               "❌ FAILED — should have error"
print("✅ PASSED\n")

print("TEST 3: return_eligibility with valid order + SKU")
result = tool_executor(make_state(
    "return_eligibility",
    order_id="ORD-101",
    sku="SKU-BT500",
))
print(result)
assert "error" not in result["tool_results"],           "❌ FAILED — got error"
assert result["tool_results"]["is_eligible"] == True,   "❌ FAILED — should be eligible"
print("✅ PASSED\n")

print("TEST 4: return_eligibility missing SKU → error")
result = tool_executor(make_state(
    "return_eligibility",
    order_id="ORD-101",
    sku=None,
))
print(result)
assert "error" in result["tool_results"],               "❌ FAILED — should have error"
print("✅ PASSED\n")

print("TEST 5: return_request with valid data")
result = tool_executor(make_state(
    "return_request",
    order_id="ORD-101",
    email="alice@example.com",
    sku="SKU-BT500",
    message="I want to return this item, it arrived damaged.",
))
print(result)
assert "error" not in result["tool_results"],               "❌ FAILED — got error"
assert result["tool_results"]["label_status"] == "Generated", "❌ FAILED — wrong label"
print("✅ PASSED\n")

print("TEST 6: identity_verification with correct credentials")
result = tool_executor(make_state(
    "identity_verification",
    order_id="ORD-102",
    email="bob@example.com",
    verified=False,
))
print(result)
assert result["tool_results"]["verified"] == True,          "❌ FAILED — should be verified"
assert result["user_context"]["identity_verified"] == True, "❌ FAILED — context not updated"
print("✅ PASSED\n")

print("TEST 7: order_status missing order_id → error")
result = tool_executor(make_state(
    "order_status",
    order_id=None,
    email="alice@example.com",
))
print(result)
assert "error" in result["tool_results"],               "❌ FAILED — should have error"
print("✅ PASSED\n")

cleanup_returns()
print("🧹 Test data cleaned up.")
print("=" * 50)
print("🎉 All tool executor tests passed!")


