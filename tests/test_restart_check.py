import sys
import httpx
import time

BASE_URL = "http://127.0.0.1:8000"

# ------------------------------------------------------------------ #
#  PHASE 1: Run with no argument → creates a session and saves thread_id
#  PHASE 2: Run with thread_id argument → checks session survived restart
# ------------------------------------------------------------------ #

if len(sys.argv) < 2:
    # PHASE 1 — create a fresh session
    print("PHASE 1: Creating a fresh session...")
    r = httpx.post(f"{BASE_URL}/chat", json={
        "message": "What is your shipping policy?",
    }, timeout=60)

    assert r.status_code == 200, "❌ FAILED — server not responding"
    data      = r.json()
    thread_id = data["thread_id"]

    print(f"\n✅ Session created successfully!")
    print(f"   thread_id : {thread_id}")
    print(f"   reply     : {data['reply'][:80]}...")

    # Verify it's in the DB right now
    r2 = httpx.get(f"{BASE_URL}/session/{thread_id}")
    assert r2.json()["status"] == "found", "❌ Session not saved to DB"
    print(f"   DB status : {r2.json()['status']} ({r2.json()['message_count']} messages)")

    print()
    print("=" * 55)
    print("NOW DO THIS:")
    print("  1. Stop the uvicorn server (Ctrl+C in Terminal 1)")
    print("  2. Restart it: uvicorn app.api.main:app --reload --port 8000")
    print("  3. Then run this command:")
    print(f"\n     python -m tests.test_restart_check {thread_id}\n")
    print("=" * 55)

else:
    # PHASE 2 — check the session survived the restart
    thread_id = sys.argv[1]
    print(f"PHASE 2: Checking if session survived restart...")
    print(f"   thread_id : {thread_id}")

    r = httpx.get(f"{BASE_URL}/session/{thread_id}")
    data = r.json()
    print(f"   result    : {data}")

    assert data["status"] == "found", (
        "❌ FAILED — session was lost after restart! "
        "SQLite persistence is not working."
    )

    print()
    print(f"✅ Session survived server restart!")
    print(f"   message_count    : {data['message_count']}")
    print(f"   identity_verified: {data['identity_verified']}")
    print()
    print("🎉 SQLite session persistence is confirmed working!")

    # Clean up
    httpx.delete(f"{BASE_URL}/session/{thread_id}")
    print("🧹 Test session cleaned up.")