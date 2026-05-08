from app.agent.state import AgentState, UserContext
from app.agent.nodes import observation_merger

def make_state(intent, tool_results=None, retrieval_results=None) -> AgentState:
    return AgentState(
        messages=[],
        thread_id="test-merger",
        user_context=UserContext(
            verified_email=None,
            active_order_id=None,
            identity_verified=False,
        ),
        last_intent=intent,
        retrieval_results=retrieval_results,
        tool_results=tool_results,
        error_state=None,
        out_of_scope_flag=False,
    )

print("=" * 50)

print("TEST 1: Order status tool result → merged context contains ORDER DATA")
result = observation_merger(make_state(
    intent="order_status",
    tool_results={
        "status":       "Delivered",
        "order_date":   "2025-04-23",
        "total_amount": 199.99,
        "items": [
            {"product_name": "NoiseShield Pro Headphones", "sku": "SKU-BT500", "price": 199.99}
        ],
    }
))
merged = result["tool_results"]["merged_context"]
print(merged)
assert "[ORDER DATA]"     in merged, "❌ FAILED — ORDER DATA section missing"
assert "Delivered"        in merged, "❌ FAILED — status missing"
assert "SKU-BT500"        in merged, "❌ FAILED — SKU missing"
print("✅ PASSED\n")

print("TEST 2: Return eligibility result → merged context contains RETURN ELIGIBILITY")
result = observation_merger(make_state(
    intent="return_eligibility",
    tool_results={
        "is_eligible":    True,
        "days_remaining": 20,
        "reason":         "Within 30-day window.",
    }
))
merged = result["tool_results"]["merged_context"]
print(merged)
assert "[RETURN ELIGIBILITY]" in merged, "❌ FAILED — section missing"
assert "True"                 in merged, "❌ FAILED — eligibility missing"
print("✅ PASSED\n")

print("TEST 3: Return request created → merged context contains RMA")
result = observation_merger(make_state(
    intent="return_request",
    tool_results={
        "rma_number":   "RMA-ABCD1234",
        "label_status": "Generated",
    }
))
merged = result["tool_results"]["merged_context"]
print(merged)
assert "[RETURN REQUEST CREATED]" in merged, "❌ FAILED — section missing"
assert "RMA-ABCD1234"             in merged, "❌ FAILED — RMA number missing"
print("✅ PASSED\n")

print("TEST 4: KB retrieval results only → merged context contains KNOWLEDGE BASE")
result = observation_merger(make_state(
    intent="policy",
    retrieval_results=[
        {
            "content":      "Returns must be made within 30 days of delivery.",
            "category":     "policy",
            "source_title": "Return & refund policy",
            "chunk_index":  0,
            "similarity":   0.91,
        }
    ]
))
merged = result["tool_results"]["merged_context"]
print(merged)
assert "[KNOWLEDGE BASE CONTEXT]"  in merged, "❌ FAILED — KB section missing"
assert "30 days"                   in merged, "❌ FAILED — KB content missing"
print("✅ PASSED\n")

print("TEST 5: Tool error → merged context contains TOOL ERROR")
result = observation_merger(make_state(
    intent="order_status",
    tool_results={"error": "Order not found."}
))
merged = result["tool_results"]["merged_context"]
print(merged)
assert "[TOOL ERROR]"    in merged, "❌ FAILED — error section missing"
assert "Order not found" in merged, "❌ FAILED — error message missing"
print("✅ PASSED\n")

print("TEST 6: No data at all → safe fallback message")
result = observation_merger(make_state(intent="faq"))
merged = result["tool_results"]["merged_context"]
print(merged)
assert "No data available" in merged, "❌ FAILED — fallback message missing"
print("✅ PASSED\n")

print("=" * 50)
print("🎉 All observation merger tests passed!")