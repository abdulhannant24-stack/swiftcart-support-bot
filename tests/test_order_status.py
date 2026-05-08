from app.tools.get_order_status import get_order_status

print("=" * 50)

print("TEST 1: Valid order + correct email → should return order details")
result = get_order_status("ORD-101", "alice@example.com")
print(result)
assert "error" not in result,                       "❌ FAILED — got error"
assert result["status"] == "Delivered",             "❌ FAILED — wrong status"
assert len(result["items"]) == 1,                   "❌ FAILED — wrong item count"
assert result["items"][0]["sku"] == "SKU-BT500",    "❌ FAILED — wrong SKU"
print("✅ PASSED\n")

print("TEST 2: Valid order + wrong email → should return error")
result = get_order_status("ORD-101", "hacker@evil.com")
print(result)
assert "error" in result,                           "❌ FAILED — should have returned error"
print("✅ PASSED\n")

print("TEST 3: Order with multiple items (ORD-102, bob)")
result = get_order_status("ORD-102", "bob@example.com")
print(result)
assert "error" not in result,                       "❌ FAILED — got error"
assert len(result["items"]) == 2,                   "❌ FAILED — should have 2 items"
print("✅ PASSED\n")

print("TEST 4: Non-existent order → should return error")
result = get_order_status("ORD-999", "alice@example.com")
print(result)
assert "error" in result,                           "❌ FAILED — should have returned error"
print("✅ PASSED\n")

print("TEST 5: Shipped order (ORD-104, alice)")
result = get_order_status("ORD-104", "alice@example.com")
print(result)
assert "error" not in result,                       "❌ FAILED — got error"
assert result["status"] == "Shipped",               "❌ FAILED — wrong status"
print("✅ PASSED\n")

print("TEST 6: Empty inputs → should return error")
result = get_order_status("", "")
print(result)
assert "error" in result,                           "❌ FAILED — should have returned error"
print("✅ PASSED\n")

print("=" * 50)
print("🎉 All order status tests passed!")