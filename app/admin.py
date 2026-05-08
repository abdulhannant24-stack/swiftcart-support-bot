import os
import time
import httpx
import streamlit as st
from dotenv import load_dotenv

load_dotenv()
# ------------------------------------------------------------------ #
#  CONFIG
# ------------------------------------------------------------------ #
API_BASE_URL   = os.getenv("API_BASE_URL", "http://127.0.0.1:8000")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "admin")

st.set_page_config(
    page_title="SwiftCart KB Admin",
    page_icon="⚙️",
    layout="wide",
)

# ------------------------------------------------------------------ #
#  PASSWORD GATE
# ------------------------------------------------------------------ #
if "admin_authenticated" not in st.session_state:
    st.session_state.admin_authenticated = False

if not st.session_state.admin_authenticated:
    st.title("⚙️ SwiftCart KB Admin")
    st.markdown("This page is restricted to administrators.")

    with st.form("login_form"):
        password = st.text_input("Admin Password", type="password")
        submit   = st.form_submit_button("Login")

    if submit:
        if password == ADMIN_PASSWORD:
            st.session_state.admin_authenticated = True
            st.rerun()
        else:
            st.error("❌ Incorrect password.")
    st.stop()


# ------------------------------------------------------------------ #
#  HELPER — API CALLS
# ------------------------------------------------------------------ #
def api_headers() -> dict:
    return {"x-admin-password": ADMIN_PASSWORD}


def get_kb_status() -> dict | None:
    try:
        r = httpx.get(
            f"{API_BASE_URL}/admin/kb-status",
            headers=api_headers(),
            timeout=15,
        )
        if r.status_code == 200:
            return r.json()
        st.error(f"API error: {r.status_code} — {r.text}")
        return None
    except Exception as e:
        st.error(f"Cannot reach API: {e}")
        return None


def upload_kb_file(file_bytes: bytes, filename: str) -> dict | None:
    try:
        r = httpx.post(
            f"{API_BASE_URL}/admin/upload-kb",
            headers=api_headers(),
            files={"file": (filename, file_bytes, "text/markdown")},
            timeout=300,  # ingestion can take a while
        )
        if r.status_code == 200:
            return r.json()
        st.error(f"Upload error: {r.status_code} — {r.text}")
        return None
    except Exception as e:
        st.error(f"Upload failed: {e}")
        return None


def delete_kb_file(source_title: str) -> bool:
    try:
        r = httpx.delete(
            f"{API_BASE_URL}/admin/delete-kb/{source_title}",
            headers=api_headers(),
            timeout=15,
        )
        return r.status_code == 200
    except Exception:
        return False


# ------------------------------------------------------------------ #
#  PAGE HEADER
# ------------------------------------------------------------------ #
st.title("⚙️ SwiftCart Knowledge Base Admin")
st.caption("Manage the knowledge base files that power the support bot.")

col1, col2 = st.columns([3, 1])
with col2:
    if st.button("🚪 Logout"):
        st.session_state.admin_authenticated = False
        st.rerun()

st.divider()

# ------------------------------------------------------------------ #
#  SECTION 1 — CURRENT KB STATUS
# ------------------------------------------------------------------ #
st.subheader("📚 Current Knowledge Base")

status_data = get_kb_status()

if status_data:
    col1, col2 = st.columns(2)
    with col1:
        st.metric("Total Files", status_data["total_files"])
    with col2:
        st.metric("Total Chunks", status_data["total_chunks"])

    st.markdown("---")

    if status_data["files"]:
        for file_info in status_data["files"]:
            col1, col2, col3, col4 = st.columns([3, 2, 1, 1])

            with col1:
                st.write(f"📄 **{file_info['source_title']}**")
            with col2:
                st.write(f"`{file_info['category']}`")
            with col3:
                st.write(f"{file_info['chunk_count']} chunks")
            with col4:
                if st.button(
                    "🗑️ Delete",
                    key=f"delete_{file_info['source_title']}",
                    type="secondary",
                ):
                    st.session_state[f"confirm_{file_info['source_title']}"] = True
                    st.rerun()

            # Confirmation dialog
            if st.session_state.get(f"confirm_{file_info['source_title']}"):
                st.warning(
                    f"Are you sure you want to delete "
                    f"**{file_info['source_title']}**? "
                    f"This will remove all {file_info['chunk_count']} chunks."
                )
                confirm_col1, confirm_col2 = st.columns(2)
                with confirm_col1:
                    if st.button(
                        "✅ Yes, delete it",
                        key=f"confirm_yes_{file_info['source_title']}",
                        type="primary",
                    ):
                        with st.spinner(f"Deleting {file_info['source_title']}..."):
                            success = delete_kb_file(file_info["source_title"])
                        if success:
                            st.success(f"✅ Deleted {file_info['source_title']}")
                            del st.session_state[f"confirm_{file_info['source_title']}"]
                            time.sleep(1)
                            st.rerun()
                        else:
                            st.error("Delete failed.")
                with confirm_col2:
                    if st.button(
                        "❌ Cancel",
                        key=f"confirm_no_{file_info['source_title']}",
                    ):
                        del st.session_state[f"confirm_{file_info['source_title']}"]
                        st.rerun()

    else:
        st.info("No files currently in the knowledge base.")

else:
    st.error("Could not load KB status. Make sure the API server is running.")

# ------------------------------------------------------------------ #
#  SECTION 2 — UPLOAD NEW KB FILE
# ------------------------------------------------------------------ #
st.divider()
st.subheader("⬆️ Upload New KB File")
st.caption(
    "Upload a Markdown (.md) or PDF (.pdf) file to add it to the knowledge base. "
    "If a file with the same name already exists, it will be replaced. "
    "Ingestion runs in the background — you can monitor progress below."
)

uploaded_file = st.file_uploader(
    "Choose a .md or .pdf file",
    type=["md", "pdf"],
    help="Markdown and PDF files are supported.",
)

if uploaded_file is not None:
    col1, col2 = st.columns(2)
    with col1:
        st.write(f"**File:** `{uploaded_file.name}`")
        st.write(f"**Size:** {len(uploaded_file.getvalue()):,} bytes")
    with col2:
        file_type = "PDF" if uploaded_file.name.endswith(".pdf") else "Markdown"
        st.write(f"**Type:** {file_type}")

    if uploaded_file.name.endswith(".md"):
        with st.expander("Preview file content"):
            preview = uploaded_file.getvalue().decode("utf-8", errors="replace")[:500]
            st.text(preview + ("..." if len(uploaded_file.getvalue()) > 500 else ""))

    if st.button("🚀 Start Ingestion", type="primary"):
        file_bytes = uploaded_file.getvalue()
        filename   = uploaded_file.name

        with st.spinner("Uploading file and starting background ingestion..."):
            try:
                r = httpx.post(
                    f"{API_BASE_URL}/admin/upload-kb",
                    headers=api_headers(),
                    files={"file": (filename, file_bytes,
                                    "text/markdown" if filename.endswith(".md")
                                    else "application/pdf")},
                    timeout=30,
                )
                if r.status_code == 200:
                    job_data = r.json()
                    st.session_state["active_job_id"]   = job_data["job_id"]
                    st.session_state["active_job_file"] = filename
                    action = "Replacing" if job_data["is_replacing"] else "Adding new"
                    st.success(
                        f"✅ {action} file **{filename}** — "
                        f"ingestion running in background. "
                        f"Watch progress below."
                    )
                else:
                    st.error(f"Upload failed: {r.text}")
            except Exception as e:
                st.error(f"Upload error: {e}")

# ------------------------------------------------------------------ #
#  SECTION 3 — LIVE JOB PROGRESS
# ------------------------------------------------------------------ #
if st.session_state.get("active_job_id"):
    st.divider()
    st.subheader("⏳ Ingestion Progress")
    job_id   = st.session_state["active_job_id"]
    job_file = st.session_state.get("active_job_file", "")

    try:
        r = httpx.get(
            f"{API_BASE_URL}/admin/job-status/{job_id}",
            headers=api_headers(),
            timeout=10,
        )
        if r.status_code == 200:
            job = r.json()
            status   = job.get("status", "unknown")
            progress = job.get("progress", 0)
            message  = job.get("message", "")

            st.write(f"**File:** `{job_file}`")

            if status == "complete":
                st.success(
                    f"✅ Ingestion complete! "
                    f"**{job.get('chunks_added', '?')}** chunks added "
                    f"under category `{job.get('category', '?')}`."
                )
                st.progress(1.0)
                if st.button("✅ Dismiss"):
                    del st.session_state["active_job_id"]
                    del st.session_state["active_job_file"]
                    st.rerun()

            elif status == "failed":
                st.error(f"❌ Ingestion failed: {message}")
                if st.button("Dismiss"):
                    del st.session_state["active_job_id"]
                    del st.session_state["active_job_file"]
                    st.rerun()

            else:
                st.progress(progress / 100, text=message)
                st.caption(f"Status: `{status}` — {progress}% complete")
                time.sleep(3)
                st.rerun()  # auto-refresh to poll progress

    except Exception as e:
        st.warning(f"Could not fetch job status: {e}")

# ------------------------------------------------------------------ #
#  SECTION 4 — DANGER ZONE
# ------------------------------------------------------------------ #
st.divider()
with st.expander("⚠️ Danger Zone"):
    st.warning(
        "The options below are destructive and cannot be undone. "
        "Use with caution."
    )
    st.markdown(
        "To fully rebuild the knowledge base from scratch, "
        "run the following command in your terminal:\n\n"
        "```\npython -m app.preprocess\n```\n\n"
        "This will wipe all existing chunks and re-ingest all files "
        "from the `KBs/` folder."
    )