import time
import httpx

BASE_URL = "http://127.0.0.1:8000"

print("=" * 50)

print("TEST 1: Health check")
r = httpx.get(f"{BASE_URL}/health")
assert r.status_code == 200,               "❌ FAILED — bad status code"
assert r.json()["status"] == "ok",         "❌ FAILED — bad health response"
print(f"  {r.json()}")
print("✅ PASSED\n")
time.sleep(3)

print("TEST 2: FAQ question — new session")
r = httpx.post(f"{BASE_URL}/chat", json={
    "message": "What is your return policy?",
}, timeout=60)
assert r.status_code == 200,               "❌ FAILED — bad status code"
data = r.json()
print(f"  thread_id : {data['thread_id']}")
print(f"  intent    : {data['intent']}")
print(f"  reply     : {data['reply'][:120]}...")
assert len(data["reply"]) > 20,            "❌ FAILED — reply too short"
assert data["thread_id"] is not None,      "❌ FAILED — no thread_id"
thread_id = data["thread_id"]
print("✅ PASSED\n")
time.sleep(3)

print("TEST 3: Follow-up message — same session (multi-turn)")
r = httpx.post(f"{BASE_URL}/chat", json={
    "message":   "What about warranty?",
    "thread_id": thread_id,
}, timeout=60)
assert r.status_code == 200,               "❌ FAILED — bad status code"
data2 = r.json()
print(f"  thread_id : {data2['thread_id']}")
print(f"  reply     : {data2['reply'][:120]}...")
assert data2["thread_id"] == thread_id,    "❌ FAILED — thread_id changed"
assert len(data2["reply"]) > 20,           "❌ FAILED — reply too short"
print("✅ PASSED\n")
time.sleep(3)

print("TEST 4: Order status without identity → should ask for email")
r = httpx.post(f"{BASE_URL}/chat", json={
    "message":  "What is the status of order ORD-101?",
    "order_id": "ORD-101",
}, timeout=60)
assert r.status_code == 200,               "❌ FAILED — bad status code"
data3 = r.json()
print(f"  intent    : {data3['intent']}")
print(f"  reply     : {data3['reply']}")
assert data3["verified"] == False,         "❌ FAILED — should not be verified"
print("✅ PASSED\n")
time.sleep(3)

print("TEST 5: Out of scope → rejection message")
r = httpx.post(f"{BASE_URL}/chat", json={
    "message": "I need legal advice about my order",
}, timeout=60)
assert r.status_code == 200,               "❌ FAILED — bad status code"
data4 = r.json()
print(f"  intent    : {data4['intent']}")
print(f"  reply     : {data4['reply'][:120]}...")
print("✅ PASSED\n")

print("TEST 6: Session delete")
r = httpx.delete(f"{BASE_URL}/session/{thread_id}")
assert r.status_code == 200,               "❌ FAILED — bad status code"
print(f"  {r.json()}")
print("✅ PASSED\n")

print("=" * 50)
print("🎉 All API tests passed!")