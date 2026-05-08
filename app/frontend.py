import uuid
import httpx
import streamlit as st
import time
import os
# ------------------------------------------------------------------ #
#  CONFIG
# ------------------------------------------------------------------ #
API_BASE_URL = os.getenv("API_BASE_URL", "http://127.0.0.1:8000")

st.set_page_config(
    page_title="SwiftCart Support",
    page_icon="🛒",
    layout="centered",
)

# ------------------------------------------------------------------ #
#  SESSION STATE INITIALISATION
#  Streamlit re-runs the entire script on every interaction.
#  st.session_state persists values across re-runs.
# ------------------------------------------------------------------ #
if "thread_id"  not in st.session_state:
    st.session_state.thread_id  = str(uuid.uuid4())

if "messages"   not in st.session_state:
    st.session_state.messages   = []   # list of {"role": "user"|"assistant", "content": str}

if "verified"   not in st.session_state:
    st.session_state.verified   = False

if "order_id"   not in st.session_state:
    st.session_state.order_id   = None

if "email"      not in st.session_state:
    st.session_state.email      = None


# ------------------------------------------------------------------ #
#  HEADER
# ------------------------------------------------------------------ #
st.title("🛒 SwiftCart Support")
st.caption("Ask me about your orders, returns, products, or policies.")

# Show session info in sidebar
with st.sidebar:
    st.header("Session Info")
    st.write(f"**Thread ID:**")
    st.code(st.session_state.thread_id, language=None)
    st.write(f"**Identity Verified:** {'✅ Yes' if st.session_state.verified else '❌ No'}")

    if st.button("🔄 Start New Session"):
        for key in ["thread_id", "messages", "verified", "order_id", "email"]:
            del st.session_state[key]
        st.rerun()

    st.divider()
    st.caption("SwiftCart Support Bot — Phase 1")


# ------------------------------------------------------------------ #
#  DISPLAY CHAT HISTORY
# ------------------------------------------------------------------ #
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])


# ------------------------------------------------------------------ #
#  CHAT INPUT
# ------------------------------------------------------------------ #
user_input = st.chat_input("Type your message here...")

if user_input:
    # 1. Display user message immediately
    st.session_state.messages.append({"role": "user", "content": user_input})
    with st.chat_message("user"):
        st.markdown(user_input)

    # 2. Call the FastAPI backend
    with st.chat_message("assistant"):
        placeholder = st.empty()
        placeholder.markdown("▌")  # typing indicator

        try:
            response = httpx.post(
                f"{API_BASE_URL}/chat",
                json={
                    "message":   user_input,
                    "thread_id": st.session_state.thread_id,
                    "order_id":  st.session_state.order_id,
                    "email":     st.session_state.email,
                    "verified":  st.session_state.verified,
                },
                timeout=60,
            )

            if response.status_code == 200:
                data  = response.json()
                reply = data["reply"]

                # Update session state from response
                st.session_state.verified  = data.get("verified", False)
                st.session_state.thread_id = data.get("thread_id", st.session_state.thread_id)

                # Simulate streaming — display reply word by word
                displayed = ""
                words     = reply.split(" ")
                for i, word in enumerate(words):
                    displayed += word + (" " if i < len(words) - 1 else "")
                    placeholder.markdown(displayed + "▌")
                    time.sleep(0.04)

                # Final display without cursor
                placeholder.markdown(reply)

            else:
                error_msg = (
                    "⚠️ I'm having trouble connecting right now. "
                    "Please try again in a moment."
                )
                placeholder.markdown(error_msg)
                reply = error_msg

        except httpx.ConnectError:
            reply = (
                "⚠️ Cannot reach the support service. "
                "Please make sure the backend server is running."
            )
            placeholder.markdown(reply)

        except httpx.TimeoutException:
            reply = (
                "⚠️ The request timed out. "
                "Please try again."
            )
            placeholder.markdown(reply)

    # 3. Save assistant reply to history
    st.session_state.messages.append({"role": "assistant", "content": reply})