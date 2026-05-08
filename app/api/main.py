import os
import shutil
from fastapi import UploadFile, File, Header, HTTPException
import time
import uuid
from fastapi import FastAPI, HTTPException, BackgroundTasks, UploadFile, File, Header
from pydantic import BaseModel
from langchain_core.messages import HumanMessage, AIMessage

from app.agent.graph import agent
from app.agent.state import AgentState, UserContext
from app.logger import log_interaction, extract_log_fields
from app.pg_checkpointer import save_session, load_session, delete_session

# ------------------------------------------------------------------ #
#  APP SETUP
# ------------------------------------------------------------------ #
app = FastAPI(
    title="SwiftCart Support Bot API",
    description="Phase 1 — local deployment",
    version="1.0.0",
)


# ------------------------------------------------------------------ #
#  REQUEST / RESPONSE MODELS
# ------------------------------------------------------------------ #
class ChatRequest(BaseModel):
    message:   str
    thread_id: str | None = None
    order_id:  str | None = None
    email:     str | None = None
    verified:  bool       = False


class ChatResponse(BaseModel):
    reply:     str
    thread_id: str
    intent:    str | None
    verified:  bool


# ------------------------------------------------------------------ #
#  SESSION HELPERS
# ------------------------------------------------------------------ #
def get_or_create_session(thread_id: str, request: ChatRequest) -> AgentState:
    """
    Loads existing session from SQLite or creates a fresh one.
    Appends the new user message to the history.
    """
    existing = load_session(thread_id)

    if existing:
        # Resume existing session — append new message
        messages = list(existing.get("messages", []))
        messages.append(HumanMessage(content=request.message))

        user_context = existing.get("user_context", {})

        # Allow frontend to pass updated order_id/email if not already set
        if request.order_id and not user_context.get("active_order_id"):
            user_context["active_order_id"] = request.order_id
        if request.email and not user_context.get("verified_email"):
            user_context["verified_email"] = request.email

        return AgentState(
            messages          = messages,
            thread_id         = thread_id,
            user_context      = UserContext(
                verified_email    = user_context.get("verified_email"),
                active_order_id   = user_context.get("active_order_id"),
                identity_verified = user_context.get("identity_verified", False),
            ),
            last_intent       = None,
            retrieval_results = None,
            tool_results      = None,
            error_state       = None,
            out_of_scope_flag = False,
        )

    # New session
    return AgentState(
        messages          = [HumanMessage(content=request.message)],
        thread_id         = thread_id,
        user_context      = UserContext(
            verified_email    = request.email,
            active_order_id   = request.order_id,
            identity_verified = request.verified,
        ),
        last_intent       = None,
        retrieval_results = None,
        tool_results      = None,
        error_state       = None,
        out_of_scope_flag = False,
    )


# ------------------------------------------------------------------ #
#  MAIN CHAT ENDPOINT
# ------------------------------------------------------------------ #
@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest, background_tasks: BackgroundTasks):
    thread_id  = request.thread_id or str(uuid.uuid4())
    session_id = str(uuid.uuid4())

    state    = get_or_create_session(thread_id, request)
    start_ms = time.time()

    try:
        result = agent.invoke(state)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Agent error: {str(e)}")

    latency_ms = (time.time() - start_ms) * 1000

    # Persist updated session to SQLite
    save_session(thread_id, result)

    # Extract last AI reply
    reply = ""
    for msg in reversed(result["messages"]):
        if isinstance(msg, AIMessage):
            reply = msg.content
            break

    if not reply:
        reply = (
            "I'm sorry, I wasn't able to generate a response. "
            "Please try again."
        )

    # Log and save session as background tasks (non-blocking)
    log_fields = extract_log_fields(result)

    def _save():
        save_session(thread_id, result)

    def _log():
        log_interaction(
            thread_id            = thread_id,
            session_id           = session_id,
            user_input           = request.message,
            intent               = log_fields["intent"],
            retrieval_results    = log_fields["retrieval_results"],
            tool_name            = log_fields["tool_name"],
            tool_args            = log_fields["tool_args"],
            tool_status          = log_fields["tool_status"],
            latency_ms           = latency_ms,
            final_response       = reply,
            final_response_type  = log_fields["final_response_type"],
            identity_verified    = log_fields["identity_verified"],
            out_of_scope_flag    = log_fields["out_of_scope_flag"],
            error_type           = log_fields["error_type"],
        )

    background_tasks.add_task(_save)
    background_tasks.add_task(_log)

    return ChatResponse(
        reply     = reply,
        thread_id = thread_id,
        intent    = log_fields["intent"],
        verified  = result["user_context"].get("identity_verified", False),
    )


# ------------------------------------------------------------------ #
#  HEALTH CHECK
# ------------------------------------------------------------------ #
@app.get("/health")
async def health():
    return {"status": "ok", "service": "SwiftCart Support Bot"}


# ------------------------------------------------------------------ #
#  SESSION ENDPOINTS
# ------------------------------------------------------------------ #
@app.delete("/session/{thread_id}")
async def clear_session(thread_id: str):
    deleted = delete_session(thread_id)
    return {
        "status":    "cleared" if deleted else "not_found",
        "thread_id": thread_id,
    }


@app.get("/session/{thread_id}")
async def get_session_info(thread_id: str):
    """Returns session metadata — useful for debugging."""
    from app.checkpointer import load_session as ls
    session = ls(thread_id)
    if not session:
        return {"status": "not_found", "thread_id": thread_id}
    return {
        "status":           "found",
        "thread_id":        thread_id,
        "message_count":    len(session.get("messages", [])),
        "identity_verified": session.get("user_context", {}).get("identity_verified", False),
        "last_intent":      session.get("last_intent"),
    }

# ------------------------------------------------------------------ #
#  ADMIN — BACKGROUND JOB STORE
#  In-memory store for tracking ingestion job progress.
# ------------------------------------------------------------------ #

job_store: dict[str, dict] = {}


def get_job(job_id: str) -> dict:
    return job_store.get(job_id, {"status": "not_found"})


def update_job(job_id: str, **kwargs):
    if job_id in job_store:
        job_store[job_id].update(kwargs)


# ------------------------------------------------------------------ #
#  ADMIN — HELPERS
# ------------------------------------------------------------------ #

def verify_admin(x_admin_password: str = Header(None)):
    from app.config import ADMIN_PASSWORD
    if x_admin_password != ADMIN_PASSWORD:
        raise HTTPException(status_code=401, detail="Invalid admin password.")


def extract_text_from_file(file_path: str, filename: str) -> str:
    """
    Extracts raw text from .md or .pdf files.
    Returns the full text as a string.
    """
    ext = os.path.splitext(filename)[1].lower()

    if ext == ".md":
        with open(file_path, "r", encoding="utf-8") as f:
            return f.read()

    elif ext == ".pdf":
        import pdfplumber
        pages = []
        with pdfplumber.open(file_path) as pdf:
            for i, page in enumerate(pdf.pages):
                text = page.extract_text()
                if text:
                    pages.append(f"[Page {i+1}]\n{text}")
        return "\n\n".join(pages)

    else:
        raise ValueError(f"Unsupported file type: {ext}")


def run_ingestion_job(
    job_id:       str,
    file_path:    str,
    filename:     str,
    source_title: str,
    category:     str,
    is_replacing: bool,
):
    """
    Full ingestion pipeline run in a background thread.
    Updates job_store with progress at each stage.
    """
    import chromadb
    import time
    from google import genai
    from google.genai import types
    from langchain_text_splitters import RecursiveCharacterTextSplitter
    from app.config import (
        GEMINI_API_KEY, GEMINI_EMBEDDING_MODEL,
        CHROMA_DIR, CHROMA_COLLECTION_NAME,
    )

    try:
        update_job(job_id, status="running", progress=10,
                   message="Extracting text from file...")

        raw_text = extract_text_from_file(file_path, filename)
        if not raw_text.strip():
            update_job(job_id, status="failed", progress=0,
                       message="File appears to be empty.")
            return

        update_job(job_id, status="running", progress=25,
                   message="Splitting into chunks...")

        splitter = RecursiveCharacterTextSplitter(
            chunk_size=200,
            chunk_overlap=40,
        )
        chunks = splitter.split_text(raw_text)

        if not chunks:
            update_job(job_id, status="failed", progress=0,
                       message="No chunks produced from file.")
            return

        # Connect to ChromaDB
        chroma_client = chromadb.PersistentClient(path=CHROMA_DIR)
        collection    = chroma_client.get_collection(name=CHROMA_COLLECTION_NAME)

        # If replacing, delete existing chunks for this source first
        if is_replacing:
            update_job(job_id, status="running", progress=30,
                       message=f"Removing existing chunks for {source_title}...")
            try:
                collection.delete(where={"source_title": source_title})
            except Exception:
                pass

        update_job(job_id, status="running", progress=35,
                   message=f"Embedding {len(chunks)} chunks with Gemini...")

        gemini_client = genai.Client(api_key=GEMINI_API_KEY)
        embeddings    = []

        for i, chunk in enumerate(chunks):
            result = gemini_client.models.embed_content(
                model=GEMINI_EMBEDDING_MODEL,
                contents=chunk,
                config=types.EmbedContentConfig(task_type="RETRIEVAL_DOCUMENT"),
            )
            embeddings.append(result.embeddings[0].values)

            if (i + 1) % 5 == 0:
                progress = 35 + int(((i + 1) / len(chunks)) * 55)
                update_job(job_id, status="running", progress=progress,
                           message=f"Embedded {i+1}/{len(chunks)} chunks...")
                time.sleep(2)

        ids       = [f"{source_title}_chunk_{i}" for i in range(len(chunks))]
        metadatas = [
            {
                "category":     category,
                "file_path":    file_path,
                "chunk_index":  i,
                "source_title": source_title,
            }
            for i in range(len(chunks))
        ]

        update_job(job_id, status="running", progress=92,
                   message="Storing chunks in ChromaDB...")

        collection.add(
            ids=ids,
            documents=chunks,
            embeddings=embeddings,
            metadatas=metadatas,
        )

        update_job(
            job_id,
            status       = "complete",
            progress     = 100,
            message      = f"Successfully ingested {len(chunks)} chunks.",
            chunks_added = len(chunks),
            category     = category,
        )

    except Exception as e:
        update_job(job_id, status="failed", progress=0,
                   message=f"Ingestion error: {str(e)}")


# ------------------------------------------------------------------ #
#  ADMIN — KB STATUS
# ------------------------------------------------------------------ #

@app.get("/admin/kb-status")
async def kb_status(x_admin_password: str = Header(None)):
    verify_admin(x_admin_password)
    try:
        import chromadb
        from app.config import CHROMA_DIR, CHROMA_COLLECTION_NAME

        client     = chromadb.PersistentClient(path=CHROMA_DIR)
        collection = client.get_collection(name=CHROMA_COLLECTION_NAME)

        results = collection.get(include=["metadatas"])
        metas   = results.get("metadatas", [])

        file_stats = {}
        for meta in metas:
            title    = meta.get("source_title", "unknown")
            category = meta.get("category", "unknown")
            if title not in file_stats:
                file_stats[title] = {"chunk_count": 0, "category": category}
            file_stats[title]["chunk_count"] += 1

        return {
            "total_chunks": len(metas),
            "total_files":  len(file_stats),
            "files": [
                {
                    "source_title": title,
                    "category":     stats["category"],
                    "chunk_count":  stats["chunk_count"],
                }
                for title, stats in sorted(file_stats.items())
            ]
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"KB status error: {str(e)}")


# ------------------------------------------------------------------ #
#  ADMIN — UPLOAD KB (async background ingestion)
# ------------------------------------------------------------------ #

@app.post("/admin/upload-kb")
async def upload_kb(
    background_tasks:  BackgroundTasks,
    file:              UploadFile = File(...),
    x_admin_password:  str = Header(None),
):
    verify_admin(x_admin_password)

    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in [".md", ".pdf"]:
        raise HTTPException(status_code=400,
                            detail="Only .md and .pdf files are accepted.")

    try:
        import chromadb
        from app.config import (
            CHROMA_DIR, CHROMA_COLLECTION_NAME, KB_DIR,
        )
        from app.preprocess import infer_category

        # Save uploaded file to KBs/
        os.makedirs(KB_DIR, exist_ok=True)
        file_path = os.path.join(KB_DIR, file.filename)
        contents  = await file.read()
        with open(file_path, "wb") as f:
            f.write(contents)

        source_title = os.path.splitext(file.filename)[0]
        category     = infer_category(file.filename)

        # Check if this source already exists in ChromaDB
        chroma_client  = chromadb.PersistentClient(path=CHROMA_DIR)
        collection     = chroma_client.get_collection(name=CHROMA_COLLECTION_NAME)
        existing       = collection.get(where={"source_title": source_title})
        is_replacing   = len(existing.get("ids", [])) > 0

        # Create job entry
        import uuid as _uuid
        job_id = str(_uuid.uuid4())
        job_store[job_id] = {
            "status":       "queued",
            "progress":     0,
            "message":      "Job queued, starting ingestion...",
            "filename":     file.filename,
            "source_title": source_title,
            "category":     category,
            "is_replacing": is_replacing,
            "chunks_added": None,
        }

        # Fire background ingestion
        background_tasks.add_task(
            run_ingestion_job,
            job_id       = job_id,
            file_path    = file_path,
            filename     = file.filename,
            source_title = source_title,
            category     = category,
            is_replacing = is_replacing,
        )

        return {
            "job_id":       job_id,
            "filename":     file.filename,
            "source_title": source_title,
            "category":     category,
            "is_replacing": is_replacing,
            "message":      "Ingestion started in background. Poll /admin/job-status/{job_id} for progress.",
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Upload error: {str(e)}")


# ------------------------------------------------------------------ #
#  ADMIN — JOB STATUS
# ------------------------------------------------------------------ #

@app.get("/admin/job-status/{job_id}")
async def job_status(
    job_id:           str,
    x_admin_password: str = Header(None),
):
    verify_admin(x_admin_password)
    job = get_job(job_id)
    if job.get("status") == "not_found":
        raise HTTPException(status_code=404, detail="Job not found.")
    return job


# ------------------------------------------------------------------ #
#  ADMIN — DELETE KB
# ------------------------------------------------------------------ #

@app.delete("/admin/delete-kb/{source_title}")
async def delete_kb(
    source_title:     str,
    x_admin_password: str = Header(None),
):
    verify_admin(x_admin_password)
    try:
        import chromadb
        from app.config import CHROMA_DIR, CHROMA_COLLECTION_NAME, KB_DIR

        chroma_client = chromadb.PersistentClient(path=CHROMA_DIR)
        collection    = chroma_client.get_collection(name=CHROMA_COLLECTION_NAME)
        collection.delete(where={"source_title": source_title})

        deleted_file = False
        for filename in os.listdir(KB_DIR):
            if os.path.splitext(filename)[0] == source_title:
                os.remove(os.path.join(KB_DIR, filename))
                deleted_file = True
                break

        return {
            "status":       "deleted",
            "source_title": source_title,
            "file_removed": deleted_file,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Delete error: {str(e)}")