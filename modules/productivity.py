
import streamlit as st
import pandas as pd
import plotly.express as px

from datetime import date, timedelta
from database.db_manager import get_connection
from modules.applications import get_applications


def initialize_productivity():

    conn = get_connection()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS productivity_goals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL UNIQUE,
            daily_goal INTEGER DEFAULT 3,
            weekly_goal INTEGER DEFAULT 15,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)

    conn.commit()
    conn.close()


def get_goals(user_id):

    initialize_productivity()

    conn = get_connection()

    row = conn.execute("""
        SELECT daily_goal, weekly_goal
        FROM productivity_goals
        WHERE user_id = ?
    """, (user_id,)).fetchone()

    conn.close()

    if row:
        return dict(row)

    return {
        "daily_goal": 3,
        "weekly_goal": 15
    }


def save_goals(user_id, daily_goal, weekly_goal):

    initialize_productivity()

    conn = get_connection()

    conn.execute("""
        INSERT INTO productivity_goals
        (user_id, daily_goal, weekly_goal)
        VALUES (?, ?, ?)

        ON CONFLICT(user_id)
        DO UPDATE SET
            daily_goal = excluded.daily_goal,
            weekly_goal = excluded.weekly_goal,
            updated_at = CURRENT_TIMESTAMP
    """, (user_id, daily_goal, weekly_goal))

    conn.commit()
    conn.close()


def prepare_data(applications):

    if not applications:
        return pd.DataFrame()

    df = pd.DataFrame([dict(row) for row in applications])

    df["application_date"] = pd.to_datetime(
        df["application_date"],
        errors="coerce"
    )

    df = df.dropna(subset=["application_date"])

    return df


def render_productivity(user_id):

    st.title("Job Search Productivity")
    st.caption("Set goals, monitor your progress and build consistency.")

    today = date.today()
    week_start = today - timedelta(days=today.weekday())
    week_end = week_start + timedelta(days=6)

    goals = get_goals(user_id)
    applications = get_applications(user_id)
    df = prepare_data(applications)

    # GOAL SETTINGS
    st.subheader("Your Application Goals")

    with st.expander("⚙️ Configure Your Goals"):

        with st.form("productivity_goals_form"):

            daily_goal = st.number_input(
                "Daily application target",
                min_value=1,
                max_value=100,
                value=int(goals["daily_goal"])
            )

            weekly_goal = st.number_input(
                "Weekly application target",
                min_value=1,
                max_value=500,
                value=int(goals["weekly_goal"])
            )

            submitted = st.form_submit_button(
                "Save Goals",
                use_container_width=True
            )

            if submitted:

                save_goals(
                    user_id,
                    daily_goal,
                    weekly_goal
                )

                st.success("Your productivity goals have been saved.")
                st.rerun()

    st.divider()

    # APPLICATION COUNTS
    if df.empty:

        daily_count = 0
        weekly_count = 0

    else:

        application_dates = df["application_date"].dt.date

        daily_count = int(
            (application_dates == today).sum()
        )

        weekly_count = int(
            (
                (application_dates >= week_start)
                & (application_dates <= week_end)
            ).sum()
        )

    daily_target = int(goals["daily_goal"])
    weekly_target = int(goals["weekly_goal"])

    daily_percent = min(
        daily_count / daily_target * 100, 100
    )

    weekly_percent = min(
        weekly_count / weekly_target * 100, 100
    )

    # PROGRESS OVERVIEW
    st.subheader("Progress Overview")

    col1, col2 = st.columns(2)

    with col1:

        st.markdown("### Daily Progress")

        st.metric(
            "Applications Today",
            f"{daily_count} / {daily_target}"
        )

        st.progress(daily_percent / 100)

        st.caption(f"{daily_percent:.1f}% of daily target completed")

        if daily_count >= daily_target:
            st.success("Daily target achieved!")
        else:
            st.info(
                f"{daily_target - daily_count} more application(s) "
                "to reach today's target."
            )

    with col2:

        st.markdown("### Weekly Progress")

        st.metric(
            "Applications This Week",
            f"{weekly_count} / {weekly_target}"
        )

        st.progress(weekly_percent / 100)

        st.caption(f"{weekly_percent:.1f}% of weekly target completed")

        if weekly_count >= weekly_target:
            st.success("Weekly target achieved!")
        else:
            st.info(
                f"{weekly_target - weekly_count} more application(s) "
                "to reach this week's target."
            )

    st.caption(
        f"Current week: {week_start.strftime('%d %b')} – "
        f"{week_end.strftime('%d %b %Y')}"
    )

    st.divider()

    # WEEKLY ACTIVITY
    st.subheader("Weekly Application Activity")

    week_days = pd.date_range(
        start=week_start,
        end=week_end,
        freq="D"
    )

    activity = pd.DataFrame({
        "Date": week_days,
        "Applications": [0] * 7
    })

    if not df.empty:

        weekly_df = df[
            (df["application_date"].dt.date >= week_start)
            & (df["application_date"].dt.date <= week_end)
        ].copy()

        if not weekly_df.empty:

            weekly_df["Date"] = (
                weekly_df["application_date"].dt.normalize()
            )

            counts = weekly_df.groupby("Date").size()

            activity["Applications"] = [
                int(counts.get(pd.Timestamp(day), 0))
                for day in activity["Date"]
            ]

    activity["Day"] = activity["Date"].dt.strftime("%a")

    fig = px.bar(
        activity,
        x="Day",
        y="Applications",
        text="Applications",
        title="Applications Submitted Each Day"
    )

    fig.add_hline(
        y=daily_target,
        line_dash="dash",
        annotation_text="Daily Target"
    )

    fig.update_layout(
        height=350,
        xaxis_title="Day",
        yaxis_title="Applications",
        showlegend=False
    )

    st.plotly_chart(fig, use_container_width=True)

    st.divider()

    # LAST 14 DAYS
    st.subheader("14-Day Application History")

    history_dates = pd.date_range(
        end=today,
        periods=14,
        freq="D"
    )

    history = pd.DataFrame({
        "Date": history_dates,
        "Applications": [0] * 14
    })

    if not df.empty:

        recent_df = df[
            df["application_date"].dt.date >=
            (today - timedelta(days=13))
        ].copy()

        if not recent_df.empty:

            recent_df["Date"] = (
                recent_df["application_date"].dt.normalize()
            )

            counts = recent_df.groupby("Date").size()

            history["Applications"] = [
                int(counts.get(pd.Timestamp(day), 0))
                for day in history["Date"]
            ]

    history["Date"] = history["Date"].dt.strftime("%d %b")

    fig = px.line(
        history,
        x="Date",
        y="Applications",
        markers=True,
        title="Your Recent Job Search Activity"
    )

    fig.update_layout(
        height=350,
        xaxis_title="Date",
        yaxis_title="Applications"
    )

    st.plotly_chart(fig, use_container_width=True)

    st.divider()

    # PRODUCTIVITY INSIGHTS
    st.subheader("Productivity Insights")

    total_applications = len(df)

    if total_applications == 0:

        st.info(
            "Your productivity insights will appear after you add "
            "your first job application."
        )

    else:

        last_14_days = df[
            df["application_date"].dt.date >=
            (today - timedelta(days=13))
        ]

        active_days = last_14_days[
            "application_date"
        ].dt.date.nunique()

        average = len(last_14_days) / 14

        c1, c2, c3 = st.columns(3)

        c1.metric(
            "Total Applications",
            total_applications
        )

        c2.metric(
            "Active Days (14 Days)",
            active_days
        )

        c3.metric(
            "Daily Average (14 Days)",
            f"{average:.1f}"
        )

        if active_days >= 10:
            st.success(
                "You have maintained application activity on "
                "multiple days over the last two weeks."
            )
        elif active_days > 0:
            st.info(
                "Your application activity is recorded. "
                "Keep your tracking consistent."
            )

    st.divider()

    st.caption(
        "Productivity figures are calculated using your saved "
        "application dates. Only recorded applications are counted."
    )
