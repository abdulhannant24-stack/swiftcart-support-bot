import os
from dotenv import load_dotenv

# Load the .env file from the project root
load_dotenv()

# Gemini API Key
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

# Paths
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
LOGS_DIR = os.path.join(BASE_DIR, "logs")
CHROMA_DIR = os.path.join(BASE_DIR, "chroma_store")
KB_DIR = os.path.join(BASE_DIR, "KBs")
DB_PATH = os.path.join(DATA_DIR, "swiftcart.db")

# ChromaDB Settings
CHROMA_COLLECTION_NAME = "swiftcart_kb"

# Retrieval Settings
RETRIEVAL_TOP_K = 8
RETRIEVAL_RERANK_TOP_N = 3
RETRIEVAL_SIMILARITY_THRESHOLD = 0.4

# LLM Settings
GEMINI_MODEL = "gemini-3.1-flash-lite-preview"
GEMINI_EMBEDDING_MODEL = "gemini-embedding-001"

# Supabase / PostgreSQL (Phase 2)
DATABASE_URL    = os.getenv("DATABASE_URL")
SUPABASE_URL    = os.getenv("SUPABASE_URL")
SUPABASE_ANON_KEY = os.getenv("SUPABASE_ANON_KEY")

# Unified intent → tool name mapping (single source of truth)
INTENT_TO_TOOL_NAME = {
    "order_status":          "get_order_status",
    "return_eligibility":    "check_return_eligibility",
    "return_request":        "create_return_request",
    "identity_verification": "verify_customer_identity",
    # These intents use helper nodes, not tools
    # but the behavior is correct and expected
    "needs_identity_verification": "identity_verification_prompt (asked for email — correct behavior)",
    "identity_mismatch":           "identity_mismatch_response (credentials failed — correct behavior)",
    "order_not_found":             "order_not_found_response (order does not exist — correct behavior)",
    "out_of_scope":                "out_of_scope_response (rejected — correct behavior)",
    "clarification_needed":        "clarifying_question (asked for clarification — correct behavior)",
    "faq":                         "RAG retrieval from FAQ KB",
    "product":                     "RAG retrieval from product KB",
    "policy":                      "RAG retrieval from policy KB",
    "troubleshooting":             "RAG retrieval from troubleshooting KB",
}

# Admin
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "admin")