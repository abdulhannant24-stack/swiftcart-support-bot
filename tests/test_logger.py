import os
import json
from app.logger import log_interaction, mask_pii, mask_email, extract_log_fields
from app.config import LOGS_DIR

print("=" * 50)

print("TEST 1: PII masking — credit card")
result = mask_pii("my card is 4111111111111111")
assert "[CARD-MASKED]" in result, "❌ FAILED"
print(f"  {result}")
print("✅ PASSED\n")

print("TEST 2: PII masking — SSN")
result = mask_pii("my SSN is 123-45-6789")
assert "[SSN-MASKED]" in result, "❌ FAILED"
print(f"  {result}")
print("✅ PASSED\n")

print("TEST 3: Email masking")
result = mask_email("alice@example.com")
assert result == "a***@example.com", f"❌ FAILED — got {result}"
print(f"  {result}")
print("✅ PASSED\n")

print("TEST 4: Write a log entry and verify it lands in the logs folder")
log_interaction(
    thread_id           = "test-thread-001",
    session_id          = "test-session-001",
    user_input          = "Where is my order ORD-101?",
    intent              = "order_status",
    retrieval_results   = [],
    tool_name           = "get_order_status",
    tool_args           = {"order_id": "ORD-101", "email": "alice@example.com"},
    tool_status         = "success",
    latency_ms          = 1234.56,
    final_response      = "Your order has been delivered.",
    final_response_type = "tool_response",
    identity_verified   = True,
    out_of_scope_flag   = False,
)

# Find today's log file
log_files = [f for f in os.listdir(LOGS_DIR) if f.endswith(".jsonl")]
assert len(log_files) > 0, "❌ FAILED — no log file created"

latest_log = os.path.join(LOGS_DIR, sorted(log_files)[-1])
with open(latest_log, "r") as f:
    lines = f.readlines()

last_entry = json.loads(lines[-1])
print(f"  Log entry written to: {latest_log}")
print(f"  thread_id:   {last_entry['thread_id']}")
print(f"  intent:      {last_entry['intent']}")
print(f"  tool_name:   {last_entry['tool_name']}")
print(f"  email masked: {last_entry['tool_args_masked']['email']}")

assert last_entry["thread_id"]  == "test-thread-001",     "❌ FAILED — wrong thread_id"
assert last_entry["intent"]     == "order_status",         "❌ FAILED — wrong intent"
assert last_entry["tool_name"]  == "get_order_status",     "❌ FAILED — wrong tool"
assert last_entry["tool_args_masked"]["email"] == "a***@example.com", \
                                                           "❌ FAILED — email not masked"
assert "4111" not in json.dumps(last_entry),               "❌ FAILED — raw card data in log"
print("✅ PASSED\n")

print("TEST 5: extract_log_fields from agent state")
mock_state = {
    "last_intent":       "order_status",
    "tool_results":      {"status": "Delivered"},
    "retrieval_results": [],
    "user_context": {
        "active_order_id":  "ORD-101",
        "verified_email":   "alice@example.com",
        "identity_verified": True,
    },
    "out_of_scope_flag": False,
    "error_state":       None,
}
fields = extract_log_fields(mock_state)
print(f"  {fields}")
assert fields["intent"]           == "order_status",       "❌ FAILED — wrong intent"
assert fields["tool_name"]        == "get_order_status",   "❌ FAILED — wrong tool"
assert fields["tool_status"]      == "success",            "❌ FAILED — wrong status"
assert fields["identity_verified"] == True,                "❌ FAILED — wrong verified"
print("✅ PASSED\n")

print("=" * 50)
print("🎉 All logger tests passed!")