from app.tools.check_return_eligibility import check_return_eligibility

print("=" * 50)

print("TEST 1: Recent order + valid SKU → should be eligible (ORD-101, SKU-BT500)")
result = check_return_eligibility("ORD-101", "SKU-BT500")
print(result)
assert result["is_eligible"] == True,       "❌ FAILED — should be eligible"
assert result["days_remaining"] > 0,        "❌ FAILED — should have days remaining"
print("✅ PASSED\n")

print("TEST 2: Expired order → should NOT be eligible (ORD-103, SKU-CB300)")
result = check_return_eligibility("ORD-103", "SKU-CB300")
print(result)
assert result["is_eligible"] == False,      "❌ FAILED — should not be eligible"
assert result["days_remaining"] == 0,       "❌ FAILED — days remaining should be 0"
print("✅ PASSED\n")

print("TEST 3: Valid order but wrong SKU → should NOT be eligible")
result = check_return_eligibility("ORD-101", "SKU-FAKE")
print(result)
assert result["is_eligible"] == False,      "❌ FAILED — SKU doesn't exist in order"
print("✅ PASSED\n")

print("TEST 4: Order that doesn't exist → should NOT be eligible")
result = check_return_eligibility("ORD-999", "SKU-BT500")
print(result)
assert result["is_eligible"] == False,      "❌ FAILED — order doesn't exist"
print("✅ PASSED\n")

print("TEST 5: Borderline order (ORD-102, 28 days ago) → should still be eligible")
result = check_return_eligibility("ORD-102", "SKU-KB200")
print(result)
assert result["is_eligible"] == True,       "❌ FAILED — should still be within window"
assert result["days_remaining"] > 0,        "❌ FAILED — should have days remaining"
print("✅ PASSED\n")

print("TEST 6: Old order (ORD-105, 90 days ago) → should NOT be eligible")
result = check_return_eligibility("ORD-105", "SKU-SP400")
print(result)
assert result["is_eligible"] == False,      "❌ FAILED — should be expired"
print("✅ PASSED\n")

print("TEST 7: Empty inputs → should NOT be eligible")
result = check_return_eligibility("", "")
print(result)
assert result["is_eligible"] == False,      "❌ FAILED — should reject empty inputs"
print("✅ PASSED\n")

print("=" * 50)
print("🎉 All return eligibility tests passed!")