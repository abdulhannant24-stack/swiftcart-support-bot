import time
import httpx

BASE_URL = "http://127.0.0.1:8000"

print("=" * 50)

print("TEST 1: Start a new session with a FAQ question")
r = httpx.post(f"{BASE_URL}/chat", json={
    "message": "What is your return policy?",
}, timeout=60)
assert r.status_code == 200,            "❌ FAILED — bad status code"
data       = r.json()
thread_id  = data["thread_id"]
print(f"  thread_id : {thread_id}")
print(f"  reply     : {data['reply'][:80]}...")
print("✅ PASSED\n")
time.sleep(3)

print("TEST 2: Check session exists in SQLite via /session endpoint")
r = httpx.get(f"{BASE_URL}/session/{thread_id}")
assert r.status_code == 200,            "❌ FAILED — bad status code"
info = r.json()
print(f"  {info}")
assert info["status"]        == "found", "❌ FAILED — session not found in DB"
assert info["message_count"] >= 2,       "❌ FAILED — should have at least 2 messages"
print("✅ PASSED\n")
time.sleep(3)

print("TEST 3: Send follow-up message on same thread — history should be preserved")
r = httpx.post(f"{BASE_URL}/chat", json={
    "message":   "What about warranty?",
    "thread_id": thread_id,
}, timeout=60)
assert r.status_code == 200,            "❌ FAILED — bad status code"
data2 = r.json()
print(f"  reply: {data2['reply'][:80]}...")
assert data2["thread_id"] == thread_id, "❌ FAILED — thread_id changed"
assert len(data2["reply"]) > 20,        "❌ FAILED — reply too short"
print("✅ PASSED\n")
time.sleep(3)

print("TEST 4: Check session message count grew")
r = httpx.get(f"{BASE_URL}/session/{thread_id}")
info2 = r.json()
print(f"  {info2}")
assert info2["message_count"] > info["message_count"], \
                                        "❌ FAILED — message count should have grown"
print(f"  Messages grew from {info['message_count']} → {info2['message_count']}")
print("✅ PASSED\n")
time.sleep(3)

print("TEST 5: Delete session and confirm it's gone")
r = httpx.delete(f"{BASE_URL}/session/{thread_id}")
assert r.status_code == 200,            "❌ FAILED — bad status code"
assert r.json()["status"] == "cleared", "❌ FAILED — should be cleared"

r2 = httpx.get(f"{BASE_URL}/session/{thread_id}")
assert r2.json()["status"] == "not_found", "❌ FAILED — session should be gone"
print("✅ PASSED\n")

print("=" * 50)
print("🎉 All persistence tests passed!")
print()
print("⚡ MANUAL STEP — verify restart persistence:")
print("   1. Note the thread_id printed in TEST 1 above")
print("   2. Restart the uvicorn server (Ctrl+C → restart)")
print("   3. Run this script again with that thread_id hardcoded in TEST 3")
print("   OR simply check /session/{thread_id} after restart — it should still return 'found'")