import uuid
from langchain_core.messages import HumanMessage, AIMessage
from app.pg_checkpointer import save_session, load_session, delete_session

print("=" * 50)

thread_id = f"test-pg-{uuid.uuid4().hex[:8]}"

print("TEST 1: Save a session and reload it")
fake_state = {
    "thread_id": thread_id,
    "messages": [
        HumanMessage(content="Hello"),
        AIMessage(content="Hi! How can I help?"),
    ],
    "user_context": {
        "verified_email":    "alice@example.com",
        "active_order_id":   "ORD-101",
        "identity_verified": True,
    },
    "last_intent":       "order_status",
    "out_of_scope_flag": False,
}

save_session(thread_id, fake_state)
loaded = load_session(thread_id)

assert loaded is not None,                                      "❌ FAILED — session not found"
assert len(loaded["messages"]) == 2,                            "❌ FAILED — wrong message count"
assert loaded["messages"][0].content == "Hello",                "❌ FAILED — wrong human message"
assert loaded["messages"][1].content == "Hi! How can I help?", "❌ FAILED — wrong AI message"
assert loaded["user_context"]["identity_verified"] == True,     "❌ FAILED — verified not persisted"
assert loaded["user_context"]["active_order_id"] == "ORD-101",  "❌ FAILED — order_id not persisted"
print(f"  Loaded {len(loaded['messages'])} messages, verified={loaded['user_context']['identity_verified']}")
print("✅ PASSED\n")

print("TEST 2: Update session with new message")
fake_state["messages"].append(HumanMessage(content="What is my order status?"))
save_session(thread_id, fake_state)
loaded2 = load_session(thread_id)
assert len(loaded2["messages"]) == 3, "❌ FAILED — updated message not saved"
print(f"  Now has {len(loaded2['messages'])} messages")
print("✅ PASSED\n")

print("TEST 3: Non-existent thread_id returns None")
result = load_session("thread-does-not-exist-xyz")
assert result is None, "❌ FAILED — should return None"
print("✅ PASSED\n")

print("TEST 4: Delete session")
deleted = delete_session(thread_id)
assert deleted == True,             "❌ FAILED — should return True"
after   = load_session(thread_id)
assert after is None,               "❌ FAILED — session should be gone"
print("✅ PASSED\n")

print("=" * 50)
print("🎉 All PostgreSQL checkpointer tests passed!")