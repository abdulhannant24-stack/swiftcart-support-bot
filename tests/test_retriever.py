import time
from langchain_core.messages import HumanMessage
from app.agent.state import AgentState, UserContext
from app.agent.nodes import retriever

def make_state(user_text: str, intent: str) -> AgentState:
    return AgentState(
        messages=[HumanMessage(content=user_text)],
        thread_id="test-retriever",
        user_context=UserContext(
            verified_email=None,
            active_order_id=None,
            identity_verified=False,
        ),
        last_intent=intent,
        retrieval_results=None,
        tool_results=None,
        error_state=None,
        out_of_scope_flag=False,
    )

print("=" * 50)

print("TEST 1: Policy query → should retrieve policy chunks")
result = retriever(make_state("What is the return policy?", "policy"))
print(f"  Retrieved {len(result['retrieval_results'])} chunks")
for c in result["retrieval_results"]:
    print(f"  [{c['category']}] {c['source_title']} — similarity: {c['similarity']}")
assert len(result["retrieval_results"]) > 0,                "❌ FAILED — no chunks retrieved"
assert result["retrieval_results"][0]["category"] == "policy", "❌ FAILED — wrong category"
print("✅ PASSED\n")
time.sleep(3)

print("TEST 2: FAQ query → should retrieve faq chunks")
result = retriever(make_state("Do you offer free shipping?", "faq"))
print(f"  Retrieved {len(result['retrieval_results'])} chunks")
for c in result["retrieval_results"]:
    print(f"  [{c['category']}] {c['source_title']} — similarity: {c['similarity']}")
assert len(result["retrieval_results"]) > 0,                "❌ FAILED — no chunks retrieved"
print("✅ PASSED\n")
time.sleep(3)

print("TEST 3: Troubleshooting query → should retrieve troubleshooting chunks")
result = retriever(make_state("My headphones won't connect via Bluetooth", "troubleshooting"))
print(f"  Retrieved {len(result['retrieval_results'])} chunks")
for c in result["retrieval_results"]:
    print(f"  [{c['category']}] {c['source_title']} — similarity: {c['similarity']}")
assert len(result["retrieval_results"]) > 0,                "❌ FAILED — no chunks retrieved"
print("✅ PASSED\n")
time.sleep(3)

print("TEST 4: Results should be sorted by similarity descending")
result = retriever(make_state("What is the warranty period?", "policy"))
scores = [c["similarity"] for c in result["retrieval_results"]]
print(f"  Similarity scores: {scores}")
assert scores == sorted(scores, reverse=True),              "❌ FAILED — not sorted correctly"
print("✅ PASSED\n")
time.sleep(3)

print("TEST 5: Results should never exceed RETRIEVAL_RERANK_TOP_N (5)")
result = retriever(make_state("Tell me about your products", "product"))
print(f"  Retrieved {len(result['retrieval_results'])} chunks")
assert len(result["retrieval_results"]) <= 5,               "❌ FAILED — too many chunks returned"
print("✅ PASSED\n")

print("=" * 50)
print("🎉 All retriever tests passed!")