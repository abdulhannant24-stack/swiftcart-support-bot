import re
import json
import time
import os
from datetime import datetime, timezone
from app.config import LOGS_DIR


# ------------------------------------------------------------------ #
#  PII MASKING FOR LOGS
# ------------------------------------------------------------------ #
def mask_pii(text: str) -> str:
    """Masks sensitive patterns before writing to logs."""
    if not text:
        return text
    text = re.sub(r"\b(?:\d[ -]?){15}\d\b", "[CARD-MASKED]", text)
    text = re.sub(r"\b\d{3}-\d{2}-\d{4}\b",  "[SSN-MASKED]",  text)
    text = re.sub(r"\b\d{9}\b",               "[ID-MASKED]",   text)
    return text


def mask_email(email: str) -> str:
    """Partially masks an email: alice@example.com → a***@example.com"""
    if not email or "@" not in email:
        return email
    local, domain = email.split("@", 1)
    return local[0] + "***@" + domain


# ------------------------------------------------------------------ #
#  LOG WRITER
# ------------------------------------------------------------------ #
def write_log(entry: dict) -> None:
    """Appends a structured JSON log entry to today's JSONL file."""
    os.makedirs(LOGS_DIR, exist_ok=True)

    today    = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    log_file = os.path.join(LOGS_DIR, f"swiftcart_{today}.jsonl")

    with open(log_file, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")


# ------------------------------------------------------------------ #
#  MAIN LOGGING FUNCTION
# ------------------------------------------------------------------ #
def log_interaction(
    thread_id:          str,
    session_id:         str,
    user_input:         str,
    intent:             str,
    retrieval_results:  list,
    tool_name:          str | None,
    tool_args:          dict | None,
    tool_status:        str | None,
    latency_ms:         float,
    final_response:     str,
    final_response_type: str,
    identity_verified:  bool,
    out_of_scope_flag:  bool,
    error_type:         str | None = None,
    token_usage:        dict | None = None,
) -> None:
    """
    Builds and writes a structured log entry.
    All PII is masked before writing.
    """

    # Mask tool args that might contain email
    masked_tool_args = None
    if tool_args:
        masked_tool_args = dict(tool_args)
        if "email" in masked_tool_args:
            masked_tool_args["email"] = mask_email(masked_tool_args["email"])

    entry = {
        "timestamp":            datetime.now(timezone.utc).isoformat(),
        "thread_id":            thread_id,
        "session_id":           session_id,
        "user_input_masked":    mask_pii(user_input),
        "intent":               intent,
        "retrieved_categories": list({
            r.get("category") for r in (retrieval_results or [])
            if r.get("category")
        }),
        "retrieved_chunk_ids":  [
            f"{r.get('source_title')}_chunk_{r.get('chunk_index')}"
            for r in (retrieval_results or [])
        ],
        "tool_name":            tool_name,
        "tool_args_masked":     masked_tool_args,
        "tool_status":          tool_status,
        "latency_ms":           round(latency_ms, 2),
        "token_usage":          token_usage,
        "final_response_type":  final_response_type,
        "error_type":           error_type,
        "identity_verified":    identity_verified,
        "out_of_scope_flag":    out_of_scope_flag,
    }

    write_log(entry)


# ------------------------------------------------------------------ #
#  HELPER: extract log fields from agent result state
# ------------------------------------------------------------------ #
def extract_log_fields(state: dict) -> dict:
    from app.config import INTENT_TO_TOOL_NAME

    intent        = state.get("last_intent", "unknown")
    tool_results  = state.get("tool_results") or {}
    error_state   = state.get("error_state") or {}
    retrieval     = state.get("retrieval_results") or []
    user_context  = state.get("user_context", {})

    TRANSACTIONAL_TOOLS = {
        "order_status", "return_eligibility",
        "return_request", "identity_verification",
    }

    tool_name   = INTENT_TO_TOOL_NAME.get(intent)
    tool_status = None
    if intent in TRANSACTIONAL_TOOLS:
        tool_status = "error" if "error" in tool_results else "success"

    if state.get("out_of_scope_flag"):
        response_type = "out_of_scope"
    elif intent == "needs_identity_verification":
        response_type = "identity_prompt"
    elif intent == "identity_mismatch":
        response_type = "identity_mismatch"
    elif intent == "order_not_found":
        response_type = "order_not_found"
    elif intent == "clarification_needed":
        response_type = "clarification"
    elif retrieval:
        response_type = "rag_response"
    elif intent in TRANSACTIONAL_TOOLS:
        response_type = "tool_response"
    else:
        response_type = "unknown"

    tool_args = None
    if intent in TRANSACTIONAL_TOOLS:
        tool_args = {
            "order_id": user_context.get("active_order_id"),
            "email":    user_context.get("verified_email"),
        }

    return {
        "intent":              intent,
        "retrieval_results":   retrieval,
        "tool_name":           tool_name,
        "tool_args":           tool_args,
        "tool_status":         tool_status,
        "final_response_type": response_type,
        "identity_verified":   user_context.get("identity_verified", False),
        "out_of_scope_flag":   state.get("out_of_scope_flag", False),
        "error_type":          error_state.get("type"),
    }