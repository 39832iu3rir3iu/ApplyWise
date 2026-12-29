
import streamlit as st
import uuid

from pathlib import Path

from config import RESUME_DIR
from database.db_manager import get_connection


MAX_FILE_SIZE = 5 * 1024 * 1024


def get_resumes(user_id):

    with get_connection() as conn:

        records = conn.execute(
            """
            SELECT *
            FROM resumes
            WHERE user_id = ?
            ORDER BY is_primary DESC, uploaded_at DESC
            """,
            (user_id,)
        ).fetchall()

    return records


def save_resume(user_id, resume_name, target_role, uploaded_file):

    if uploaded_file is None:
        return False, "Please select a PDF resume."

    if Path(uploaded_file.name).suffix.lower() != ".pdf":
        return False, "Only PDF files are supported."

    file_bytes = uploaded_file.getvalue()

    if not file_bytes.startswith(b"%PDF-"):
        return False, "The uploaded file is not a valid PDF."

    if len(file_bytes) > MAX_FILE_SIZE:
        return False, "Resume size must be 5 MB or less."

    unique_name = f"{uuid.uuid4().hex}.pdf"

    file_path = RESUME_DIR / unique_name

    try:

        with get_connection() as conn:

            conn.execute(
                """
                INSERT INTO resumes (
                    user_id,
                    resume_name,
                    target_role,
                    file_name,
                    file_path
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    user_id,
                    resume_name.strip(),
                    target_role.strip(),
                    uploaded_file.name,
                    str(file_path)
                )
            )

            file_path.write_bytes(file_bytes)

            conn.commit()

        return True, "Resume uploaded successfully!"

    except Exception:

        if file_path.exists():
            file_path.unlink()

        return False, "Unable to save resume. Please try again."


def delete_resume(user_id, resume_id):

    with get_connection() as conn:

        record = conn.execute(
            """
            SELECT file_path
            FROM resumes
            WHERE id = ? AND user_id = ?
            """,
            (resume_id, user_id)
        ).fetchone()

        if not record:
            return False

        file_path = Path(record["file_path"])

        conn.execute(
            """
            DELETE FROM resumes
            WHERE id = ? AND user_id = ?
            """,
            (resume_id, user_id)
        )

        conn.commit()

    if file_path.exists():
        file_path.unlink()

    return True


def set_primary_resume(user_id, resume_id):

    with get_connection() as conn:

        exists = conn.execute(
            """
            SELECT id FROM resumes
            WHERE id = ? AND user_id = ?
            """,
            (resume_id, user_id)
        ).fetchone()

        if not exists:
            return False

        conn.execute(
            "UPDATE resumes SET is_primary = 0 WHERE user_id = ?",
            (user_id,)
        )

        conn.execute(
            """
            UPDATE resumes
            SET is_primary = 1
            WHERE id = ? AND user_id = ?
            """,
            (resume_id, user_id)
        )

        conn.commit()

    return True


def render_resumes(user_id):

    st.title("📄 Resume Management")

    st.caption(
        "Upload, organize and manage your professional resumes."
    )

    resumes = get_resumes(user_id)

    total = len(resumes)

    primary = sum(
        resume["is_primary"] == 1
        for resume in resumes
    )

    col1, col2 = st.columns(2)

    col1.metric("Total Resumes", total)
    col2.metric("Primary Resume", "Set" if primary else "Not Set")

    st.divider()

    # Upload section
    st.subheader("Upload New Resume")

    with st.form("resume_upload_form", clear_on_submit=True):

        resume_name = st.text_input(
            "Resume Name",
            placeholder="Example: Data Analyst Resume"
        )

        target_role = st.text_input(
            "Target Job Role",
            placeholder="Example: Data Analyst"
        )

        uploaded_file = st.file_uploader(
            "Upload Resume (PDF only)",
            type=["pdf"]
        )

        submitted = st.form_submit_button(
            "Upload Resume",
            use_container_width=True
        )

        if submitted:

            if not resume_name.strip():

                st.error("Please enter a resume name.")

            elif not target_role.strip():

                st.error("Please enter the target job role.")

            else:

                success, message = save_resume(
                    user_id,
                    resume_name,
                    target_role,
                    uploaded_file
                )

                if success:
                    st.success(message)
                    st.rerun()

                else:
                    st.error(message)

    st.divider()

    # Resume list
    st.subheader("Your Uploaded Resumes")

    if not resumes:

        st.info("No resumes uploaded yet.")

        return

    for resume in resumes:

        with st.container(border=True):

            col1, col2 = st.columns([4, 1])

            with col1:

                st.markdown(
                    f"### 📄 {resume['resume_name']}"
                )

                st.caption(
                    f"Target Role: {resume['target_role'] or 'Not specified'}"
                )

                st.caption(
                    f"Original File: {resume['file_name']}"
                )

                st.caption(
                    f"Uploaded: {resume['uploaded_at']}"
                )

            with col2:

                if resume["is_primary"]:

                    st.success("Primary Resume")

                else:

                    if st.button(
                        "Set Primary",
                        key=f"primary_{resume['id']}"
                    ):

                        set_primary_resume(
                            user_id,
                            resume["id"]
                        )

                        st.rerun()

            file_path = Path(resume["file_path"])

            if file_path.is_file():

                pdf_bytes = file_path.read_bytes()

                st.download_button(
                    "⬇️ Download Resume",
                    data=pdf_bytes,
                    file_name=resume["file_name"],
                    mime="application/pdf",
                    key=f"download_{resume['id']}",
                    use_container_width=True
                )

                with st.expander("Preview Resume"):

                    st.caption(
                        "Use the download option to open the PDF in your viewer."
                    )

            else:

                st.warning("Resume file is missing.")

            if st.button(
                "🗑️ Delete Resume",
                key=f"delete_{resume['id']}"
            ):

                delete_resume(
                    user_id,
                    resume["id"]
                )

                st.success("Resume deleted successfully.")
                st.rerun()
