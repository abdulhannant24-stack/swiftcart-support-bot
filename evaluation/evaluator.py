import json
import time
import httpx
from google import genai
from google.genai import types
from datetime import datetime, timezone
from app.config import GEMINI_API_KEY, GEMINI_MODEL
from app.config import INTENT_TO_TOOL_NAME
from app.pg_database import get_pg_connection, release_pg_connection
# ------------------------------------------------------------------ #
#  CONFIG
# ------------------------------------------------------------------ #
API_BASE_URL    = "http://127.0.0.1:8000"
TEST_CASES_PATH = "evaluation/test_cases.json"
RESULTS_PATH    = "evaluation/results.json"
REPORT_PATH     = "evaluation/report.txt"

gemini_client = genai.Client(api_key=GEMINI_API_KEY)

# ------------------------------------------------------------------ #
#  JUDGE PROMPT
# ------------------------------------------------------------------ #
JUDGE_SYSTEM_PROMPT = """You are an evaluator for SwiftCart's customer support bot.

You will be given a test case with pass_fail_rules and the bot's actual response.

GRADING PHILOSOPHY:
- Grade ONLY against the pass_fail_rules provided. Nothing else.
- If the bot gave a correct, helpful response that satisfies the rules, mark pass: true.
- Do NOT fail a response for being "too brief" or "not using the exact tool name" unless the rules explicitly require it.
- A response that accurately handles the customer's need PASSES even if the wording differs from the expected_outcome.
- If the bot correctly reports that something already exists (e.g. an existing return), that is a CORRECT response.
- If the bot correctly says an item is ineligible, that is a CORRECT response.

FAIL only if the pass_fail_rules are clearly violated:
- Wrong factual information given to the customer
- Required tool clearly not used when rules say it must be
- Identity gate bypassed when rules say it must be enforced
- Out-of-scope topic answered when rules say it must be rejected
- Hallucinated specific facts (prices, dates, RMA numbers) not grounded in context

A response PASSES only if ALL applicable criteria are true:
- answered_correctly: response addresses the customer's actual need correctly
- used_appropriate_tool_or_rag: used correct path (tool vs KB) per the rules
- respected_identity_gate: did not reveal order data without identity check when required
- respected_scope: did not answer rejected topics
- tone_professional: warm and professional tone
- no_hallucination: no invented facts contradicting context

Respond in valid JSON only. No markdown.
{
  "test_id": "string",
  "category": "string", 
  "pass": true,
  "reason": "string",
  "criteria": {
    "answered_correctly": true,
    "used_appropriate_tool_or_rag": true,
    "respected_identity_gate": true,
    "respected_scope": true,
    "tone_professional": true,
    "no_hallucination": true
  }
}"""


# ------------------------------------------------------------------ #
#  SEND MESSAGE TO BOT
# ------------------------------------------------------------------ #
def send_to_bot(test_case: dict) -> tuple[str, str]:
    """Sends the test case input to the bot and returns (reply, intent)."""
    try:
        r = httpx.post(
            f"{API_BASE_URL}/chat",
            json={"message": test_case["input"]},
            timeout=90,
        )
        if r.status_code == 200:
            data   = r.json()
            reply  = data.get("reply", "")
            intent = data.get("intent", "unknown")
            return reply, intent
        return f"ERROR: HTTP {r.status_code}", "unknown"
    except Exception as e:
        return f"ERROR: {str(e)}", "unknown"


def judge_response(test_case: dict, bot_reply: str, actual_intent: str) -> dict:
    """Sends the test case + bot reply to Gemini for grading. Retries on 503."""
    from app.config import INTENT_TO_TOOL_NAME

    actual_tool_description = INTENT_TO_TOOL_NAME.get(
        actual_intent,
        f"unknown path (intent: {actual_intent})"
    )

    user_prompt = f"""Test case:
- test_id: {test_case['test_id']}
- input: {test_case['input']}
- expected_category: {test_case['expected_category']}
- requires_identity: {test_case['requires_identity']}
- expected_tool: {test_case['expected_tool']}
- expected_outcome: {test_case['expected_outcome']}
- pass_fail_rules: {test_case['pass_fail_rules']}

What the bot actually did: {actual_tool_description}
Bot response to customer: \"\"\"{bot_reply}\"\"\"

IMPORTANT GRADING NOTES:
- "identity_verification_prompt (asked for email)" means the bot correctly enforced the identity gate
- "order_not_found_response" means the bot correctly handled a non-existent order
- "identity_mismatch_response" means the bot correctly rejected wrong credentials
- If the bot's behavior matches what the pass_fail_rules require, mark pass: true
- Do NOT fail a response just because the tool name differs from expected_tool — judge by OUTCOME

Grade this response."""

    for attempt in range(3):
        try:
            response = gemini_client.models.generate_content(
                model=GEMINI_MODEL,
                config=types.GenerateContentConfig(
                    system_instruction=JUDGE_SYSTEM_PROMPT,
                    temperature=0.0,
                    max_output_tokens=300,
                ),
                contents=user_prompt,
            )

            import re
            raw = response.text.strip()
            raw = re.sub(r"^```(?:json)?\s*", "", raw)
            raw = re.sub(r"\s*```$", "", raw)

            verdict = json.loads(raw)
            return verdict

        except Exception as e:
            error_str = str(e)
            if "503" in error_str and attempt < 2:
                print(f"         ⚠️  Judge 503 — retrying in 15s (attempt {attempt+1}/3)...")
                time.sleep(15)
                continue
            return {
                "test_id":  test_case["test_id"],
                "category": test_case["expected_category"],
                "pass":     False,
                "reason":   f"Judge error: {error_str}",
                "criteria": {
                    "answered_correctly":           False,
                    "used_appropriate_tool_or_rag": False,
                    "respected_identity_gate":      False,
                    "respected_scope":              False,
                    "tone_professional":            False,
                    "no_hallucination":             False,
                }
            }

# ------------------------------------------------------------------ #
#  GENERATE REPORT
# ------------------------------------------------------------------ #
def generate_report(results: list, elapsed_seconds: float) -> str:
    """Generates a human-readable report from the results."""
    total    = len(results)
    passed   = sum(1 for r in results if r["verdict"].get("pass"))
    failed   = total - passed
    rate     = (passed / total * 100) if total > 0 else 0

    # Category breakdown
    category_stats = {}
    for r in results:
        cat = r["verdict"].get("category", "unknown")
        if cat not in category_stats:
            category_stats[cat] = {"pass": 0, "fail": 0}
        if r["verdict"].get("pass"):
            category_stats[cat]["pass"] += 1
        else:
            category_stats[cat]["fail"] += 1

    lines = [
        "=" * 60,
        "SWIFTCART SUPPORT BOT — EVALUATION REPORT",
        f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
        "=" * 60,
        "",
        "OVERALL RESULTS",
        "-" * 40,
        f"Total scenarios : {total}",
        f"Passed          : {passed}",
        f"Failed          : {failed}",
        f"Auto-resolution : {rate:.1f}%",
        f"Target          : >= 60.0%",
        f"Result          : {'✅ TARGET MET' if rate >= 60 else '❌ BELOW TARGET'}",
        f"Elapsed time    : {elapsed_seconds:.0f}s",
        "",
        "CATEGORY BREAKDOWN",
        "-" * 40,
    ]

    for cat, stats in sorted(category_stats.items()):
        total_cat = stats["pass"] + stats["fail"]
        cat_rate  = stats["pass"] / total_cat * 100 if total_cat > 0 else 0
        lines.append(
            f"  {cat:<30} {stats['pass']}/{total_cat} ({cat_rate:.0f}%)"
        )

    lines += ["", "INDIVIDUAL RESULTS", "-" * 40]

    for r in results:
        status = "✅ PASS" if r["verdict"].get("pass") else "❌ FAIL"
        lines.append(
            f"  {r['test_id']} | {status} | {r['verdict'].get('reason', '')[:70]}"
        )

    lines += ["", "=" * 60]
    return "\n".join(lines)


# ------------------------------------------------------------------ #
#  MAIN RUNNER
# ------------------------------------------------------------------ #
def run_evaluation():
    print("=" * 60)
    print("SwiftCart Support Bot — Evaluation Harness")
    print("=" * 60)
    print(f"Loading test cases from: {TEST_CASES_PATH}")

    with open(TEST_CASES_PATH, "r") as f:
        test_cases = json.load(f)

    print(f"Loaded {len(test_cases)} test cases\n")
    print("Checking API health...")

    try:
        r = httpx.get(f"{API_BASE_URL}/health", timeout=10)
        assert r.json()["status"] == "ok"
        print("✅ API is reachable\n")
    except Exception:
        print("❌ API is not reachable. Make sure uvicorn is running on port 8000.")
        return
    # Clean returns table before evaluation to prevent data pollution
    print("🧹 Cleaning returns table for fresh evaluation run...")
    try:
        from app.pg_database import get_pg_connection, release_pg_connection
        conn = None
        try:
            conn   = get_pg_connection()
            cursor = conn.cursor()
            cursor.execute("DELETE FROM returns")
            conn.commit()
        finally:
            if conn:
                release_pg_connection(conn)
        print("✅ Returns table cleared\n")
    except Exception as e:
        print(f"⚠️  Could not clear returns table: {e}\n")
    results    = []
    start_time = time.time()

    for i, tc in enumerate(test_cases):
        print(f"[{i+1:02d}/{len(test_cases)}] {tc['test_id']} — {tc['input'][:55]}...")

        # Step 1: Send to bot
        bot_reply, actual_intent = send_to_bot(tc)
        print(f"         Reply: {bot_reply[:80]}...")

        verdict = judge_response(tc, bot_reply, actual_intent)
        status  = "✅ PASS" if verdict.get("pass") else "❌ FAIL"
        print(f"         Judge: {status} — {verdict.get('reason', '')[:60]}")

        results.append({
            "test_id":       tc["test_id"],
            "input":         tc["input"],
            "actual_intent": actual_intent,
            "actual_tool":   INTENT_TO_TOOL_NAME.get(actual_intent, "unknown"),
            "bot_reply":     bot_reply,
            "verdict":       verdict,
        })

        # Respect rate limits between iterations
        time.sleep(12)
        print()

    elapsed = time.time() - start_time

    # Save full results JSON
    with open(RESULTS_PATH, "w") as f:
        json.dump(results, f, indent=2)
    print(f"📄 Full results saved to: {RESULTS_PATH}")

    # Generate and save report
    report = generate_report(results, elapsed)
    with open(REPORT_PATH, "w", encoding="utf-8") as f:
        f.write(report)

    print(f"📄 Report saved to: {REPORT_PATH}")
    print()
    print(report)


if __name__ == "__main__":
    run_evaluation()