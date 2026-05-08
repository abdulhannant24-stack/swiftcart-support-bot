import sqlite3
import json
import os
from datetime import datetime, timezone
from app.config import DATA_DIR

# ------------------------------------------------------------------ #
#  SESSION PERSISTENCE — SQLite backed
#  Stores and retrieves full agent state per thread_id.
#  Replaces the in-memory session_store dict in api/main.py
# ------------------------------------------------------------------ #

DB_PATH = os.path.join(DATA_DIR, "swiftcart.db")


def get_connection():
    os.makedirs(DATA_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def create_sessions_table():
    """Creates the sessions table if it doesn't exist."""
    conn = get_connection()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS sessions (
            thread_id    TEXT PRIMARY KEY,
            state_json   TEXT NOT NULL,
            updated_at   TEXT NOT NULL
        )
    """)
    conn.commit()
    conn.close()


def save_session(thread_id: str, state: dict) -> None:
    """
    Persists agent state to SQLite.
    Serialises messages to a JSON-safe format.
    """
    from langchain_core.messages import HumanMessage, AIMessage

    # Convert message objects to serialisable dicts
    serialisable_messages = []
    for msg in state.get("messages", []):
        if isinstance(msg, HumanMessage):
            serialisable_messages.append({"role": "human", "content": msg.content})
        elif isinstance(msg, AIMessage):
            serialisable_messages.append({"role": "ai", "content": msg.content})

    storable = {
        "thread_id":         state.get("thread_id"),
        "messages":          serialisable_messages,
        "user_context":      state.get("user_context", {}),
        "last_intent":       state.get("last_intent"),
        "out_of_scope_flag": state.get("out_of_scope_flag", False),
    }

    conn = get_connection()
    conn.execute("""
        INSERT INTO sessions (thread_id, state_json, updated_at)
        VALUES (?, ?, ?)
        ON CONFLICT(thread_id) DO UPDATE SET
            state_json = excluded.state_json,
            updated_at = excluded.updated_at
    """, (
        thread_id,
        json.dumps(storable),
        datetime.now(timezone.utc).isoformat(),
    ))
    conn.commit()
    conn.close()


def load_session(thread_id: str) -> dict | None:
    """
    Loads a previous session from SQLite.
    Returns None if the thread_id doesn't exist.
    Deserialises messages back to LangChain message objects.
    """
    from langchain_core.messages import HumanMessage, AIMessage

    conn    = get_connection()
    row     = conn.execute(
        "SELECT state_json FROM sessions WHERE thread_id = ?",
        (thread_id,)
    ).fetchone()
    conn.close()

    if row is None:
        return None

    stored = json.loads(row["state_json"])

    # Deserialise messages back to LangChain objects
    messages = []
    for m in stored.get("messages", []):
        if m["role"] == "human":
            messages.append(HumanMessage(content=m["content"]))
        elif m["role"] == "ai":
            messages.append(AIMessage(content=m["content"]))

    stored["messages"] = messages
    return stored


def delete_session(thread_id: str) -> bool:
    """Deletes a session. Returns True if it existed."""
    conn    = get_connection()
    cursor  = conn.execute(
        "DELETE FROM sessions WHERE thread_id = ?",
        (thread_id,)
    )
    conn.commit()
    conn.close()
    return cursor.rowcount > 0


# Ensure table exists on import
create_sessions_table()