# SwiftCart Support Bot

A production-grade B2C customer support chatbot for SwiftCart, an electronics e-commerce store. Built with FastAPI, LangGraph, Google Gemini, ChromaDB, and Supabase PostgreSQL.

---

## What It Does

SwiftCart Support Bot handles customer support queries end-to-end with no human intervention for:

- **Order status** — looks up live order data after verifying customer identity
- **Return eligibility** — checks if an item is within the 30-day return window
- **Return requests** — creates RMA numbers and generates return labels
- **Product questions** — answers spec, feature, and compatibility questions from the KB
- **Policies** — explains return, warranty, and shipping policies
- **FAQ** — handles account, payment, and shipping questions
- **Troubleshooting** — guides customers through device issues step by step
- **Out-of-scope rejection** — rejects legal, medical, and prompt injection attempts

---

## Architecture

```
Customer → Streamlit UI → FastAPI → LangGraph Agent → Gemini LLM
                                         │
                              ┌──────────┼──────────┐
                              │          │          │
                           ChromaDB  Supabase   Gemini
                           (KB/RAG)  (Orders)  (Embed)
```

### LangGraph Pipeline

Every message flows through a deterministic graph:

```
input_normalizer → pii_masker → scope_classifier
    → [out of scope]  → canned rejection
    → [in scope]      → identity_gate
        → [needs verification] → ask for credentials
        → [mismatch]           → reject with message
        → [order not found]    → not found message
        → [pass]               → route by intent
            → [greeting]            → response_composer
            → [faq/product/policy/troubleshooting] → retriever → response_composer
            → [order_status/return_*]              → tool_executor → response_composer
            → [unclear]             → clarifying question
```

---

## Tech Stack

| Component | Technology |
|---|---|
| LLM | Google Gemini (`gemini-3.1-flash-lite-preview`) |
| Embeddings | Google Gemini (`gemini-embedding-001`) |
| Agent framework | LangGraph |
| API backend | FastAPI |
| Chat UI | Streamlit |
| Admin UI | Streamlit |
| Vector store | ChromaDB (persistent) |
| Database | Supabase PostgreSQL |
| Session persistence | PostgreSQL (custom checkpointer) |
| Logging | Structured JSONL |
| Containerisation | Docker + Docker Compose |

---

## Project Structure

```
support-agent v2.0/
├── .env                          # API keys and DB credentials
├── requirements.txt
├── Dockerfile.backend
├── Dockerfile.frontend
├── docker-compose.yml
├── KBs/                          # 6 markdown knowledge base files
├── app/
│   ├── config.py                 # Central config + INTENT_TO_TOOL_NAME
│   ├── pg_database.py            # PostgreSQL connection pool
│   ├── pg_checkpointer.py        # Session persistence
│   ├── preprocess.py             # KB ingestion (chunk_size=200)
│   ├── logger.py                 # JSONL structured logging
│   ├── frontend.py               # Chat UI (port 8501)
│   ├── admin.py                  # KB admin UI (port 8502)
│   ├── tools/
│   │   ├── verify_identity.py
│   │   ├── get_order_status.py
│   │   ├── check_return_eligibility.py
│   │   └── create_return_request.py
│   ├── agent/
│   │   ├── state.py              # AgentState + UserContext
│   │   ├── nodes.py              # All LangGraph nodes
│   │   └── graph.py              # Graph wiring + routing
│   └── api/
│       └── main.py               # FastAPI endpoints
├── chroma_store/                 # Persistent vector store
├── evaluation/
│   ├── test_cases.json           # 30 test scenarios
│   ├── evaluator.py              # Automated eval with Gemini judge
│   └── pipeline_trace.py        # Per-test-case failure tracer
└── logs/                         # JSONL conversation logs
```

---

## Setup

### Prerequisites

- Python 3.11+
- A Google Gemini API key
- A Supabase project (free tier works)

### 1. Clone and create virtual environment

```bash
git clone <your-repo-url>
cd "support-agent v2.0"
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # Mac/Linux
pip install -r requirements.txt
pip install pdfplumber --break-system-packages
```

### 2. Configure environment variables

Create a `.env` file in the project root:

```env
GEMINI_API_KEY=your_gemini_api_key
DATABASE_URL=your_supabase_transaction_pooler_url
SUPABASE_URL=your_supabase_project_url
SUPABASE_ANON_KEY=your_supabase_anon_key
ADMIN_PASSWORD=your_admin_password
```

### 3. Set up the database

```bash
python -m app.pg_database     # Creates schema in Supabase
python -m app.pg_seed         # Seeds mock order data
```

### 4. Build the knowledge base

```bash
python -m app.preprocess      # Ingests all KBs into ChromaDB
```

---

## Running Locally

Open 3 terminals:

```bash
# Terminal 1 — Backend API
uvicorn app.api.main:app --reload --port 8000

# Terminal 2 — Chat UI
streamlit run app/frontend.py

# Terminal 3 — Admin UI
streamlit run app/admin.py --server.port 8502
```

- Chat UI: http://localhost:8501
- Admin UI: http://localhost:8502
- API docs: http://localhost:8000/docs

---

## Running with Docker

```bash
docker compose build
docker compose up
```

The admin UI is not yet containerised — run it locally as Terminal 3 above.

---

## API Endpoints

### Chat

| Method | Endpoint | Description |
|---|---|---|
| POST | `/chat` | Send a message |
| GET | `/health` | Health check |
| DELETE | `/session/{thread_id}` | Clear a session |
| GET | `/session/{thread_id}` | Get session info |

### Admin (requires `x-admin-password` header)

| Method | Endpoint | Description |
|---|---|---|
| GET | `/admin/kb-status` | List KB files and chunk counts |
| POST | `/admin/upload-kb` | Upload `.md` or `.pdf` file |
| GET | `/admin/job-status/{job_id}` | Poll ingestion progress |
| DELETE | `/admin/delete-kb/{source_title}` | Remove file from KB |

---

## Evaluation

Run the full 30-scenario evaluation suite:

```bash
# Server must be running on port 8000
python -m evaluation.evaluator
```

Trace a specific failing test case:

```bash
python -m evaluation.pipeline_trace TC-017
```

**Target:** ≥ 60% auto-resolution rate
**Achieved:** 80%+

---

## Knowledge Base

The KB consists of 6 markdown files in `KBs/`:

- `faq.md` — account, payments, shipping FAQs
- `products.md` — product catalog with specs
- `policy.md` — return, warranty, sustainability policies
- `troubleshooting.md` — device troubleshooting guides
- `shipping.md` — shipping information
- `returns.md` — returns process

To add or update KB content, use the Admin UI at port 8502 or place `.md`/`.pdf` files in `KBs/` and run `python -m app.preprocess`.

---

## Identity Verification

For order status and return requests, the bot enforces identity verification:

1. Customer provides order ID and email
2. Bot verifies against Supabase orders table
3. If matched — proceeds with the request
4. If mismatched — rejects with a safe message
5. If order not found — responds with not found message

---

## Key Design Decisions

**Single Gemini call for classification** — scope check, intent classification, and entity extraction happen in one API call to minimise latency.

**Greeting fast path** — pure greetings (`hello`, `hi`, etc.) bypass the Gemini classifier entirely and go straight to response generation, cutting latency significantly.

**Connection pooling** — PostgreSQL connections are pooled (`min=1, max=5`) to avoid cold TCP handshakes on every request while respecting Supabase free tier limits.

**Retry logic** — all Gemini API calls (classifier, embeddings, composer) retry up to 3 times with 3-second backoff to handle intermittent API instability.

**No guardrail LLM call** — the output guardrail was eliminated. Its safety rules are folded into the response composer system prompt, removing a full Gemini round-trip per transactional response.

---

## Environment Notes

- Only confirmed working Gemini models: `gemini-3.1-flash-lite-preview` and `gemini-embedding-001`
- Supabase free tier supports max 15 concurrent connections — pool is capped at 5
- `chroma_store/` persists between Docker restarts via volume mount — do not remove
- Background ingestion job state is in-memory and lost on server restart

---

## License

Private project — SwiftCart internal tooling.