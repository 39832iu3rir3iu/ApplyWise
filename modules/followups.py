
import streamlit as st
import pandas as pd

from datetime import date, timedelta
from modules.applications import get_applications
from database.db_manager import get_connection


FOLLOWUP_STATUSES = ["Pending", "Completed"]


# ==========================================================
# INITIALIZE FOLLOW-UP TABLE
# ==========================================================

def initialize_followups():

    with get_connection() as conn:

        conn.execute("""
            CREATE TABLE IF NOT EXISTS application_followups (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                application_id INTEGER NOT NULL,
                followup_date TEXT NOT NULL,
                note TEXT,
                status TEXT DEFAULT 'Pending',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id),
                FOREIGN KEY (application_id) REFERENCES applications(id)
            )
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_followups_user_date
            ON application_followups(user_id, followup_date)
        """)

        conn.commit()


# ==========================================================
# GET FOLLOW-UPS
# ==========================================================

def get_followups(user_id):

    initialize_followups()

    with get_connection() as conn:

        rows = conn.execute("""
            SELECT
                f.id,
                f.application_id,
                f.followup_date,
                f.note,
                f.status,
                f.created_at,
                a.company_name,
                a.job_title
            FROM application_followups f
            JOIN applications a
                ON f.application_id = a.id
            WHERE f.user_id = ?
              AND a.user_id = ?
            ORDER BY f.followup_date ASC, f.id DESC
        """, (user_id, user_id)).fetchall()

        return rows


# ==========================================================
# ADD FOLLOW-UP
# ==========================================================

def add_followup(user_id, application_id, followup_date, note):

    initialize_followups()

    with get_connection() as conn:

        application = conn.execute("""
            SELECT id FROM applications
            WHERE id = ? AND user_id = ?
        """, (application_id, user_id)).fetchone()

        if not application:
            return False

        conn.execute("""
            INSERT INTO application_followups
            (
                user_id,
                application_id,
                followup_date,
                note
            )
            VALUES (?, ?, ?, ?)
        """, (
            user_id,
            application_id,
            str(followup_date),
            note.strip()
        ))

        conn.commit()

    return True


# ==========================================================
# UPDATE FOLLOW-UP
# ==========================================================

def update_followup(
    user_id,
    followup_id,
    followup_date,
    note,
    status
):

    with get_connection() as conn:

        conn.execute("""
            UPDATE application_followups
            SET
                followup_date = ?,
                note = ?,
                status = ?
            WHERE id = ?
              AND user_id = ?
        """, (
            str(followup_date),
            note.strip(),
            status,
            followup_id,
            user_id
        ))

        conn.commit()


# ==========================================================
# QUICK COMPLETE FOLLOW-UP
# ==========================================================

def complete_followup(user_id, followup_id):

    with get_connection() as conn:

        conn.execute("""
            UPDATE application_followups
            SET status = 'Completed'
            WHERE id = ?
              AND user_id = ?
        """, (followup_id, user_id))

        conn.commit()


# ==========================================================
# DELETE FOLLOW-UP
# ==========================================================

def delete_followup(user_id, followup_id):

    with get_connection() as conn:

        conn.execute("""
            DELETE FROM application_followups
            WHERE id = ?
              AND user_id = ?
        """, (followup_id, user_id))

        conn.commit()


# ==========================================================
# AUTOMATIC FOLLOW-UP NOTIFICATIONS
# ==========================================================

def sync_followup_alerts(user_id):

    try:

        # Lazy import avoids circular imports.
        from modules.notifications import sync_followup_notifications

        sync_followup_notifications(user_id)

    except Exception as error:

        st.warning(
            f"Follow-up notification sync could not complete: {error}"
        )


# ==========================================================
# PREPARE FOLLOW-UP DATA
# ==========================================================

def prepare_followup_data(followups):

    df = pd.DataFrame([dict(row) for row in followups])

    if df.empty:
        return df

    df["followup_date"] = pd.to_datetime(
        df["followup_date"],
        errors="coerce"
    )

    return df


# ==========================================================
# FOLLOW-UP CATEGORY
# ==========================================================

def get_followup_category(row, today):

    if row["status"] == "Completed":
        return "Completed"

    followup_date = row["followup_date"]

    if pd.isna(followup_date):
        return "Invalid Date"

    followup_date = followup_date.date()

    if followup_date < today:
        return "Overdue"

    elif followup_date == today:
        return "Due Today"

    return "Upcoming"


# ==========================================================
# RENDER FOLLOW-UP TRACKER
# ==========================================================

def render_followups(user_id):

    st.title("Smart Follow-up Tracker")

    st.caption(
        "Manage application follow-ups, monitor deadlines "
        "and stay updated with automatic reminders."
    )

    initialize_followups()

    # Trigger notification synchronization.
    sync_followup_alerts(user_id)

    applications = get_applications(user_id)

    followups = get_followups(user_id)

    today = date.today()

    df = prepare_followup_data(followups)

    # ------------------------------------------------------
    # CATEGORIZE FOLLOW-UPS
    # ------------------------------------------------------

    if not df.empty:

        df["category"] = df.apply(
            lambda row: get_followup_category(row, today),
            axis=1
        )

        overdue = df[df["category"] == "Overdue"]

        today_items = df[df["category"] == "Due Today"]

        upcoming = df[df["category"] == "Upcoming"]

        completed = df[df["category"] == "Completed"]

    else:

        overdue = pd.DataFrame()
        today_items = pd.DataFrame()
        upcoming = pd.DataFrame()
        completed = pd.DataFrame()

    # ------------------------------------------------------
    # OVERVIEW METRICS
    # ------------------------------------------------------

    st.subheader("Follow-up Overview")

    c1, c2, c3, c4, c5 = st.columns(5)

    c1.metric("Total", len(df))
    c2.metric("Overdue", len(overdue))
    c3.metric("Due Today", len(today_items))
    c4.metric("Upcoming", len(upcoming))
    c5.metric("Completed", len(completed))

    st.divider()

    # ------------------------------------------------------
    # REMINDER CENTER
    # ------------------------------------------------------

    st.subheader("Reminder Center")

    if not overdue.empty:

        st.error(
            f"{len(overdue)} follow-up(s) need your attention."
        )

        for _, row in overdue.iterrows():

            with st.container(border=True):

                st.markdown(
                    f"**{row['company_name']} — {row['job_title']}**"
                )

                st.caption(
                    f"Due date: {row['followup_date'].strftime('%d %b %Y')}"
                )

                if row["note"]:
                    st.write(row["note"])

                if st.button(
                    "Mark Completed",
                    key=f"overdue_complete_{row['id']}"
                ):

                    complete_followup(user_id, row["id"])

                    st.success("Follow-up completed.")

                    st.rerun()

    if not today_items.empty:

        st.warning(
            f"{len(today_items)} follow-up(s) are due today."
        )

        for _, row in today_items.iterrows():

            with st.container(border=True):

                st.markdown(
                    f"**{row['company_name']} — {row['job_title']}**"
                )

                if row["note"]:
                    st.write(row["note"])

                if st.button(
                    "Mark Completed",
                    key=f"today_complete_{row['id']}"
                ):

                    complete_followup(user_id, row["id"])

                    st.success("Follow-up completed.")

                    st.rerun()

    if overdue.empty and today_items.empty:

        st.success("No overdue or today's pending follow-ups.")

    st.divider()

    # ------------------------------------------------------
    # UPCOMING FOLLOW-UPS
    # ------------------------------------------------------

    st.subheader("Upcoming Follow-ups")

    if upcoming.empty:

        st.info("No upcoming follow-ups scheduled.")

    else:

        upcoming_display = upcoming[
            [
                "company_name",
                "job_title",
                "followup_date",
                "note"
            ]
        ].copy()

        upcoming_display["followup_date"] = (
            upcoming_display["followup_date"].dt.strftime("%d %b %Y")
        )

        upcoming_display.columns = [
            "Company",
            "Job Title",
            "Follow-up Date",
            "Notes"
        ]

        st.dataframe(
            upcoming_display,
            use_container_width=True,
            hide_index=True
        )

    st.divider()

    # ------------------------------------------------------
    # ADD FOLLOW-UP
    # ------------------------------------------------------

    st.subheader("Schedule New Follow-up")

    if not applications:

        st.info(
            "Add a job application first to schedule a follow-up."
        )

    else:

        app_options = {
            f"{a['company_name']} - {a['job_title']} (ID: {a['id']})": a["id"]
            for a in applications
        }

        with st.form("add_followup_form"):

            selected_app = st.selectbox(
                "Select Job Application",
                list(app_options.keys())
            )

            followup_date = st.date_input(
                "Follow-up Date",
                value=today + timedelta(days=7),
                min_value=today
            )

            note = st.text_area(
                "Follow-up Notes",
                placeholder=(
                    "Example: Check application status or "
                    "prepare a polite follow-up message."
                )
            )

            submitted = st.form_submit_button(
                "Schedule Follow-up",
                use_container_width=True
            )

            if submitted:

                success = add_followup(
                    user_id,
                    app_options[selected_app],
                    followup_date,
                    note
                )

                if success:

                    st.success("Follow-up scheduled successfully!")

                    st.rerun()

                else:

                    st.error("Unable to schedule this follow-up.")

    st.divider()

    # ------------------------------------------------------
    # ALL FOLLOW-UP RECORDS
    # ------------------------------------------------------

    st.subheader("All Follow-up Records")

    if df.empty:

        st.info("No follow-up records available yet.")

        return

    filter_status = st.selectbox(
        "Filter Follow-ups",
        [
            "All",
            "Pending",
            "Completed",
            "Overdue",
            "Due Today",
            "Upcoming"
        ]
    )

    filtered = df.copy()

    if filter_status in ["Pending", "Completed"]:

        filtered = filtered[
            filtered["status"] == filter_status
        ]

    elif filter_status != "All":

        filtered = filtered[
            filtered["category"] == filter_status
        ]

    display = filtered[
        [
            "company_name",
            "job_title",
            "followup_date",
            "status",
            "category",
            "note"
        ]
    ].copy()

    display["followup_date"] = (
        display["followup_date"].dt.strftime("%d %b %Y")
    )

    display.columns = [
        "Company",
        "Job Title",
        "Follow-up Date",
        "Status",
        "Category",
        "Notes"
    ]

    st.dataframe(
        display,
        use_container_width=True,
        hide_index=True
    )

    st.divider()

    # ------------------------------------------------------
    # MANAGE FOLLOW-UP
    # ------------------------------------------------------

    st.subheader("Manage Follow-up")

    followup_options = {
        (
            f"#{row['id']} | "
            f"{row['company_name']} | "
            f"{row['job_title']}"
        ): row

        for row in followups
    }

    selected_label = st.selectbox(
        "Select Follow-up to Manage",
        list(followup_options.keys())
    )

    selected = followup_options[selected_label]

    with st.form("edit_followup_form"):

        current_date = pd.to_datetime(
            selected["followup_date"]
        ).date()

        new_date = st.date_input(
            "Update Date",
            value=current_date,
            key=f"edit_date_{selected['id']}"
        )

        new_note = st.text_area(
            "Update Notes",
            value=selected["note"] or "",
            key=f"edit_note_{selected['id']}"
        )

        new_status = st.selectbox(
            "Update Status",
            FOLLOWUP_STATUSES,
            index=(
                1 if selected["status"] == "Completed" else 0
            ),
            key=f"edit_status_{selected['id']}"
        )

        save = st.form_submit_button(
            "Save Changes",
            use_container_width=True
        )

        if save:

            update_followup(
                user_id,
                selected["id"],
                new_date,
                new_note,
                new_status
            )

            st.success("Follow-up updated successfully!")

            st.rerun()

    if st.button(
        "Delete Selected Follow-up",
        type="secondary",
        key="delete_selected_followup"
    ):

        delete_followup(user_id, selected["id"])

        st.success("Follow-up deleted.")

        st.rerun()
