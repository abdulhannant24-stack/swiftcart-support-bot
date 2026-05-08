from app.tools.verify_identity import verify_customer_identity

print("=" * 50)
print("TEST 1: Correct email and order ID → should be verified")
result = verify_customer_identity("ORD-101", "alice@example.com")
print(result)
assert result["verified"] == True, "❌ FAILED"
print("✅ PASSED\n")

print("TEST 2: Wrong email → should NOT be verified")
result = verify_customer_identity("ORD-101", "wrong@example.com")
print(result)
assert result["verified"] == False, "❌ FAILED"
print("✅ PASSED\n")

print("TEST 3: Order that doesn't exist → should NOT be verified")
result = verify_customer_identity("ORD-999", "alice@example.com")
print(result)
assert result["verified"] == False, "❌ FAILED"
print("✅ PASSED\n")

print("TEST 4: Empty inputs → should NOT be verified")
result = verify_customer_identity("", "")
print(result)
assert result["verified"] == False, "❌ FAILED"
print("✅ PASSED\n")

print("TEST 5: Bob's order with correct email → should be verified")
result = verify_customer_identity("ORD-102", "bob@example.com")
print(result)
assert result["verified"] == True, "❌ FAILED"
print("✅ PASSED\n")

print("=" * 50)
print("🎉 All identity verification tests passed!")