from app.tools.create_return_request import create_return_request
from app.pg_database import get_pg_connection

def cleanup_returns():
    """Removes test return records from PostgreSQL so tests are repeatable."""
    conn = get_pg_connection()
    conn.cursor().execute("DELETE FROM returns")
    conn.commit()
    conn.close()

# Start clean
cleanup_returns()

print("=" * 50)

print("TEST 1: Valid eligible item → should create RMA (ORD-101, SKU-BT500)")
result = create_return_request("ORD-101", "SKU-BT500", "Item arrived damaged")
print(result)
assert "error" not in result,                           "❌ FAILED — got error"
assert result["rma_number"].startswith("RMA-"),         "❌ FAILED — bad RMA format"
assert result["label_status"] == "Generated",           "❌ FAILED — wrong label status"
rma_1 = result["rma_number"]
print("✅ PASSED\n")

print("TEST 2: Same item again → should FAIL (duplicate return)")
result = create_return_request("ORD-101", "SKU-BT500", "Trying again")
print(result)
assert "error" in result,                               "❌ FAILED — should reject duplicate"
print("✅ PASSED\n")

print("TEST 3: Expired order → should FAIL (ORD-103, SKU-CB300)")
result = create_return_request("ORD-103", "SKU-CB300", "Changed my mind")
print(result)
assert "error" in result,                               "❌ FAILED — should reject expired order"
print("✅ PASSED\n")

print("TEST 4: SKU not in order → should FAIL")
result = create_return_request("ORD-101", "SKU-FAKE", "Wrong item")
print(result)
assert "error" in result,                               "❌ FAILED — should reject invalid SKU"
print("✅ PASSED\n")

print("TEST 5: Order doesn't exist → should FAIL")
result = create_return_request("ORD-999", "SKU-BT500", "Does not exist")
print(result)
assert "error" in result,                               "❌ FAILED — should reject missing order"
print("✅ PASSED\n")

print("TEST 6: Empty reason → should FAIL")
result = create_return_request("ORD-102", "SKU-KB200", "")
print(result)
assert "error" in result,                               "❌ FAILED — should reject empty reason"
print("✅ PASSED\n")

print("TEST 7: Second valid item on different order → should create new RMA (ORD-108, SKU-BT500)")
result = create_return_request("ORD-108", "SKU-BT500", "Not as described")
print(result)
assert "error" not in result,                           "❌ FAILED — got error"
assert result["rma_number"].startswith("RMA-"),         "❌ FAILED — bad RMA format"
assert result["rma_number"] != rma_1,                   "❌ FAILED — RMA should be unique"
print("✅ PASSED\n")

print("TEST 8: Verify both RMAs are in PostgreSQL")
conn = get_pg_connection()
rows = conn.cursor()
rows.execute("SELECT * FROM returns")
rows = rows.fetchall()
conn.close()
print(f"  Returns in DB: {len(rows)}")
for row in rows:
    print(f"  {dict(row)}")
assert len(rows) == 2,                                  "❌ FAILED — should have exactly 2 returns"
print("✅ PASSED\n")

# Clean up
cleanup_returns()
print("🧹 Test data cleaned up.")
print("=" * 50)
print("🎉 All create return request tests passed!")