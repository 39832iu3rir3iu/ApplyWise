
import logging
import streamlit as st
import pandas as pd

from datetime import date

from database.db_manager import get_connection
from modules.followups import get_followups
from modules.applications import get_applications


logger = logging.getLogger(__name__)


# ==========================================================
# INITIALIZE NOTIFICATIONS
# ==========================================================

def initialize_notifications():

    with get_connection() as conn:

        conn.execute("""
            CREATE TABLE IF NOT EXISTS notifications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                message TEXT NOT NULL,
                notification_type TEXT DEFAULT 'Info',
                reference_id INTEGER,
                is_read INTEGER DEFAULT 0,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,

                UNIQUE(user_id, title, reference_id),

                FOREIGN KEY (user_id)
                    REFERENCES users(id)
                    ON DELETE CASCADE
            )
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_notifications_user
            ON notifications(user_id, created_at)
        """)


# ==========================================================
# CREATE NOTIFICATION
# ==========================================================

def create_notification(
    user_id,
    title,
    message,
    notification_type="Info",
    reference_id=None
):

    if not user_id or not str(title or "").strip():
        return None

    title = str(title).strip()
    message = str(message or "").strip()
    notification_type = str(
        notification_type or "Info"
    ).strip()

    try:

        initialize_notifications()

        with get_connection() as conn:

            cursor = conn.execute("""
                INSERT OR IGNORE INTO notifications
                (
                    user_id,
                    title,
                    message,
                    notification_type,
                    reference_id
                )
                VALUES (?, ?, ?, ?, ?)
            """, (
                user_id,
                title,
                message,
                notification_type,
                reference_id
            ))

            if cursor.rowcount > 0:
                return cursor.lastrowid

            # If an existing notification was ignored,
            # return its existing ID.
            existing = conn.execute("""
                SELECT id
                FROM notifications
                WHERE user_id = ?
                AND title = ?
                AND reference_id IS ?
                ORDER BY id DESC
                LIMIT 1
            """, (
                user_id,
                title,
                reference_id
            )).fetchone()

            return existing["id"] if existing else None

    except Exception:

        logger.exception(
            "Notification creation failed for user %s.",
            user_id
        )

        return None


# ==========================================================
# GET NOTIFICATIONS
# ==========================================================

def get_notifications(user_id):

    initialize_notifications()

    with get_connection() as conn:

        return conn.execute("""
            SELECT *
            FROM notifications
            WHERE user_id = ?
            ORDER BY created_at DESC, id DESC
        """, (user_id,)).fetchall()


# ==========================================================
# MARK NOTIFICATION AS READ
# ==========================================================

def mark_as_read(user_id, notification_id):

    with get_connection() as conn:

        cursor = conn.execute("""
            UPDATE notifications
            SET is_read = 1
            WHERE id = ?
            AND user_id = ?
        """, (
            notification_id,
            user_id
        ))

        return cursor.rowcount > 0


def mark_all_as_read(user_id):

    with get_connection() as conn:

        cursor = conn.execute("""
            UPDATE notifications
            SET is_read = 1
            WHERE user_id = ?
            AND is_read = 0
        """, (user_id,))

        return cursor.rowcount


# ==========================================================
# DELETE NOTIFICATION
# ==========================================================

def delete_notification(user_id, notification_id):

    with get_connection() as conn:

        cursor = conn.execute("""
            DELETE FROM notifications
            WHERE id = ?
            AND user_id = ?
        """, (
            notification_id,
            user_id
        ))

        return cursor.rowcount > 0


# ==========================================================
# FOLLOW-UP NOTIFICATIONS
# ==========================================================

def sync_followup_notifications(user_id):

    today = date.today()

    try:
        followups = get_followups(user_id)

    except Exception:

        logger.exception(
            "Unable to retrieve follow-ups for notifications."
        )

        return 0

    created_count = 0

    for item in followups:

        if item["status"] != "Pending":
            continue

        try:

            due_date = date.fromisoformat(
                str(item["followup_date"])
            )

        except (ValueError, TypeError):
            continue

        if due_date < today:

            notification_type = "Overdue"

            title = (
                f"Overdue follow-up: "
                f"{item['company_name']}"
            )

            message = (
                f"Your follow-up for {item['job_title']} "
                f"was scheduled for {due_date}."
            )

        elif due_date == today:

            notification_type = "Reminder"

            title = (
                f"Follow-up due today: "
                f"{item['company_name']}"
            )

            message = (
                f"Today is your scheduled follow-up date "
                f"for {item['job_title']}."
            )

        else:
            continue

        notification_id = create_notification(
            user_id=user_id,
            title=title,
            message=message,
            notification_type=notification_type,
            reference_id=item["id"]
        )

        if notification_id:
            created_count += 1

    return created_count


# ==========================================================
# APPLICATION NOTIFICATIONS
# ==========================================================

def sync_application_notifications(user_id):

    try:
        applications = get_applications(user_id)

    except Exception:

        logger.exception(
            "Unable to retrieve applications for notifications."
        )

        return 0

    created_count = 0

    for application in applications:

        title = (
            f"Application status: "
            f"{application['company_name']}"
        )

        message = (
            f"Your application for {application['job_title']} "
            f"currently has status: {application['status']}."
        )

        notification_id = create_notification(
            user_id=user_id,
            title=title,
            message=message,
            notification_type="Application",
            reference_id=application["id"]
        )

        if notification_id:
            created_count += 1

    return created_count


# ==========================================================
# NOTIFICATION CENTER
# ==========================================================

def render_notifications(user_id):

    st.title("Notification Center")

    st.caption(
        "Manage your job-search reminders and updates."
    )

    try:

        initialize_notifications()

        sync_followup_notifications(user_id)
        sync_application_notifications(user_id)

        notifications = get_notifications(user_id)

    except Exception:

        logger.exception(
            "Notification Center could not be loaded."
        )

        st.error(
            "Unable to load notifications. "
            "Please try again."
        )

        return

    if not notifications:

        st.info("No notifications available.")
        return

    df = pd.DataFrame([
        dict(item) for item in notifications
    ])

    unread = df[df["is_read"] == 0]
    read = df[df["is_read"] == 1]

    # ------------------------------------------------------
    # OVERVIEW
    # ------------------------------------------------------

    st.subheader("Notification Overview")

    c1, c2, c3 = st.columns(3)

    c1.metric("Total", len(df))
    c2.metric("Unread", len(unread))
    c3.metric("Read", len(read))

    if len(unread) > 0:

        if st.button(
            "Mark All as Read",
            use_container_width=True
        ):

            mark_all_as_read(user_id)
            st.rerun()

    st.divider()

    # ------------------------------------------------------
    # FILTER
    # ------------------------------------------------------

    st.subheader("Your Notifications")

    filter_type = st.selectbox(
        "Filter",
        [
            "All",
            "Unread",
            "Read",
            "Overdue",
            "Reminder",
            "Application",
            "job_alert",
        ]
    )

    filtered = df.copy()

    if filter_type == "Unread":

        filtered = filtered[
            filtered["is_read"] == 0
        ]

    elif filter_type == "Read":

        filtered = filtered[
            filtered["is_read"] == 1
        ]

    elif filter_type != "All":

        filtered = filtered[
            filtered["notification_type"] == filter_type
        ]

    if filtered.empty:

        st.info(
            "No notifications found for this filter."
        )

    else:

        for _, item in filtered.iterrows():

            notification_id = int(item["id"])

            with st.container(border=True):

                col1, col2 = st.columns([5, 1])

                with col1:

                    if item["is_read"] == 0:

                        st.markdown(
                            f"**🔵 {item['title']}**"
                        )

                    else:

                        st.markdown(
                            f"**{item['title']}**"
                        )

                    st.write(item["message"])

                    st.caption(
                        f"Type: {item['notification_type']} | "
                        f"Created: {item['created_at']}"
                    )

                with col2:

                    if item["is_read"] == 0:

                        if st.button(
                            "Mark Read",
                            key=f"read_{notification_id}"
                        ):

                            mark_as_read(
                                user_id,
                                notification_id
                            )

                            st.rerun()

                    if st.button(
                        "Delete",
                        key=f"delete_{notification_id}"
                    ):

                        delete_notification(
                            user_id,
                            notification_id
                        )

                        st.rerun()
