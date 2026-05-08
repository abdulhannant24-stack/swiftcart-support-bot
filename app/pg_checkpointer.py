import json
from datetime import datetime, timezone
from app.pg_database import get_pg_connection, release_pg_connection


def save_session(thread_id: str, state: dict) -> None:
    from langchain_core.messages import HumanMessage, AIMessage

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

    conn = None
    try:
        conn   = get_pg_connection()
        cursor = conn.cursor()

        cursor.execute("""
            INSERT INTO sessions (thread_id, state_json, updated_at)
            VALUES (%s, %s, %s)
            ON CONFLICT (thread_id) DO UPDATE SET
                state_json = EXCLUDED.state_json,
                updated_at = EXCLUDED.updated_at
        """, (
            thread_id,
            json.dumps(storable),
            datetime.now(timezone.utc).isoformat(),
        ))

        conn.commit()

    except Exception as e:
        print(f"[checkpointer] save_session error: {e}")

    finally:
        if conn:
            release_pg_connection(conn)


def load_session(thread_id: str) -> dict | None:
    from langchain_core.messages import HumanMessage, AIMessage

    conn = None
    try:
        conn   = get_pg_connection()
        cursor = conn.cursor()

        cursor.execute(
            "SELECT state_json FROM sessions WHERE thread_id = %s",
            (thread_id,)
        )
        row = cursor.fetchone()

        if row is None:
            return None

        stored = json.loads(row["state_json"])

        messages = []
        for m in stored.get("messages", []):
            if m["role"] == "human":
                messages.append(HumanMessage(content=m["content"]))
            elif m["role"] == "ai":
                messages.append(AIMessage(content=m["content"]))

        stored["messages"] = messages
        return stored

    except Exception as e:
        print(f"[checkpointer] load_session error: {e}")
        return None

    finally:
        if conn:
            release_pg_connection(conn)


def delete_session(thread_id: str) -> bool:
    conn = None
    try:
        conn   = get_pg_connection()
        cursor = conn.cursor()

        cursor.execute(
            "DELETE FROM sessions WHERE thread_id = %s",
            (thread_id,)
        )
        deleted = cursor.rowcount > 0
        conn.commit()
        return deleted

    except Exception as e:
        print(f"[checkpointer] delete_session error: {e}")
        return False

    finally:
        if conn:
            release_pg_connection(conn)