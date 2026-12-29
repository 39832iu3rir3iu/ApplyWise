
import streamlit as st
import pandas as pd
import plotly.express as px

from datetime import date, timedelta

from modules.applications import get_applications
from modules.opportunities import get_opportunities
from modules.followups import get_followups, complete_followup

from database.db_manager import get_status_history


# ==================================================
# DATA PREPARATION
# ==================================================

def prepare_application_data(applications):

    if not applications:
        return pd.DataFrame()

    df = pd.DataFrame([
        dict(row) for row in applications
    ])

    if "application_date" in df.columns:

        df["application_date"] = pd.to_datetime(
            df["application_date"],
            errors="coerce"
        )

    return df


def prepare_history_data(history):

    if not history:
        return pd.DataFrame()

    df = pd.DataFrame([
        dict(row) for row in history
    ])

    if "changed_at" in df.columns:

        df["changed_at"] = pd.to_datetime(
            df["changed_at"],
            errors="coerce"
        )

    return df


# ==================================================
# CALCULATE APPLICATION METRICS
# ==================================================

def calculate_dashboard_metrics(df):

    if df.empty:

        return {
            "total": 0,
            "applied": 0,
            "under_review": 0,
            "interviews": 0,
            "assessments": 0,
            "offers": 0,
            "rejected": 0,
            "withdrawn": 0,
            "pending": 0,
            "interview_rate": 0,
            "offer_rate": 0,
            "response_rate": 0
        }

    status = df["status"].fillna("Unknown")

    total = len(df)

    applied = int((status == "Applied").sum())

    under_review = int(
        (status == "Under Review").sum()
    )

    interviews = int(
        (status == "Interview").sum()
    )

    assessments = int(
        (status == "Assessment").sum()
    )

    offers = int(
        (status == "Offer Received").sum()
    )

    rejected = int(
        (status == "Rejected").sum()
    )

    withdrawn = int(
        (status == "Withdrawn").sum()
    )

    pending = applied + under_review + assessments

    interview_stage = interviews + assessments + offers

    responses = (
        under_review
        + interviews
        + assessments
        + offers
        + rejected
    )

    return {
        "total": total,
        "applied": applied,
        "under_review": under_review,
        "interviews": interviews,
        "assessments": assessments,
        "offers": offers,
        "rejected": rejected,
        "withdrawn": withdrawn,
        "pending": pending,
        "interview_rate": (
            interview_stage / total * 100
            if total else 0
        ),
        "offer_rate": (
            offers / total * 100
            if total else 0
        ),
        "response_rate": (
            responses / total * 100
            if total else 0
        )
    }


# ==================================================
# WEEKLY APPLICATION ACTIVITY
# ==================================================

def calculate_weekly_activity(df):

    today = date.today()

    current_start = today - timedelta(days=6)

    previous_start = today - timedelta(days=13)

    previous_end = today - timedelta(days=7)

    if df.empty or "application_date" not in df.columns:

        return 0, 0

    valid_dates = df.dropna(
        subset=["application_date"]
    ).copy()

    valid_dates["application_day"] = (
        valid_dates["application_date"].dt.date
    )

    current_count = len(
        valid_dates[
            valid_dates["application_day"].between(
                current_start,
                today
            )
        ]
    )

    previous_count = len(
        valid_dates[
            valid_dates["application_day"].between(
                previous_start,
                previous_end
            )
        ]
    )

    return current_count, previous_count


# ==================================================
# SMART PERFORMANCE INSIGHTS
# ==================================================

def generate_dashboard_insights(
    metrics,
    weekly_current,
    weekly_previous
):

    insights = []

    total = metrics["total"]

    if total == 0:

        insights.append(
            "Start by adding your first job application."
        )

        return insights

    if metrics["interview_rate"] >= 30:

        insights.append(
            "Your interview-stage conversion is strong. "
            "Continue tracking your interview progress."
        )

    elif metrics["interview_rate"] > 0:

        insights.append(
            "Some applications are reaching the interview stage. "
            "Review your application targeting and preparation."
        )

    else:

        insights.append(
            "No applications are currently in the interview stage. "
            "Review role requirements and improve your application targeting."
        )

    if metrics["offer_rate"] > 0:

        insights.append(
            f"You have received {metrics['offers']} offer(s). "
            "Keep tracking your application outcomes."
        )

    else:

        insights.append(
            "No offers are recorded yet. Keep monitoring responses "
            "and maintaining a consistent application process."
        )

    if weekly_current > weekly_previous:

        insights.append(
            "Your application activity has increased compared "
            "with the previous seven-day period."
        )

    elif weekly_current < weekly_previous:

        insights.append(
            "Your application activity is lower than the previous "
            "seven-day period."
        )

    else:

        insights.append(
            "Your application activity is unchanged compared "
            "with the previous seven-day period."
        )

    if metrics["pending"] > 0:

        insights.append(
            f"{metrics['pending']} applications are currently "
            "in Applied, Under Review or Assessment status."
        )

    return insights


# ==================================================
# SMART FOLLOW-UP DATA PREPARATION
# ==================================================

def prepare_dashboard_followups(user_id):

    followups = get_followups(user_id)

    if not followups:
        return pd.DataFrame()

    df = pd.DataFrame([
        dict(row) for row in followups
    ])

    df["followup_date"] = pd.to_datetime(
        df["followup_date"],
        errors="coerce"
    )

    today = date.today()

    df["category"] = "Upcoming"

    for index, row in df.iterrows():

        if row["status"] == "Completed":

            df.at[index, "category"] = "Completed"
            continue

        followup_date = row["followup_date"]

        if pd.isna(followup_date):

            df.at[index, "category"] = "Invalid Date"

        elif followup_date.date() < today:

            df.at[index, "category"] = "Overdue"

        elif followup_date.date() == today:

            df.at[index, "category"] = "Due Today"

        else:

            df.at[index, "category"] = "Upcoming"

    return df


# ==================================================
# SMART FOLLOW-UP DASHBOARD SECTION
# ==================================================

def render_dashboard_followups(user_id):

    st.subheader("📅 Smart Follow-up Overview")

    df = prepare_dashboard_followups(user_id)

    if df.empty:

        st.info(
            "No follow-ups scheduled yet. "
            "Schedule your first follow-up from Follow-up Tracker."
        )

        return

    pending = df[df["status"] == "Pending"]

    overdue = pending[
        pending["category"] == "Overdue"
    ]

    today_items = pending[
        pending["category"] == "Due Today"
    ]

    upcoming = pending[
        pending["category"] == "Upcoming"
    ]

    completed = df[
        df["status"] == "Completed"
    ]

    # --------------------------------------------------
    # FOLLOW-UP METRICS
    # --------------------------------------------------

    c1, c2, c3, c4 = st.columns(4)

    c1.metric("Overdue", len(overdue))

    c2.metric("Due Today", len(today_items))

    c3.metric("Upcoming", len(upcoming))

    c4.metric("Completed", len(completed))

    st.divider()

    # --------------------------------------------------
    # PRIORITY FOLLOW-UPS
    # --------------------------------------------------

    st.markdown("#### Needs Your Attention")

    priority_items = pd.concat(
        [overdue, today_items]
    )

    if not priority_items.empty:

        for _, row in priority_items.iterrows():

            with st.container(border=True):

                col1, col2 = st.columns([4, 1])

                with col1:

                    st.markdown(
                        f"**{row['company_name']} — "
                        f"{row['job_title']}**"
                    )

                    due_date = row["followup_date"].strftime(
                        "%d %b %Y"
                    )

                    if row["category"] == "Overdue":

                        st.error(
                            f"Overdue · Due {due_date}"
                        )

                    else:

                        st.warning(
                            f"Due Today · {due_date}"
                        )

                    if row["note"]:

                        st.caption(row["note"])

                with col2:

                    if st.button(
                        "Complete",
                        key=f"dashboard_complete_{row['id']}",
                        use_container_width=True
                    ):

                        complete_followup(
                            user_id,
                            row["id"]
                        )

                        st.rerun()

    else:

        st.success(
            "No overdue or today's pending follow-ups."
        )

    # --------------------------------------------------
    # UPCOMING FOLLOW-UPS
    # --------------------------------------------------

    st.markdown("#### Next Scheduled Follow-ups")

    if upcoming.empty:

        st.info("No upcoming follow-ups.")

    else:

        upcoming_display = upcoming.sort_values(
            "followup_date"
        ).head(5).copy()

        upcoming_display["followup_date"] = (
            upcoming_display["followup_date"].dt.strftime(
                "%d %b %Y"
            )
        )

        upcoming_display = upcoming_display[
            [
                "company_name",
                "job_title",
                "followup_date",
                "note"
            ]
        ]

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


# ==================================================
# MAIN DASHBOARD
# ==================================================

def render_dashboard(user_id, full_name):

    st.title("📊 Application Intelligence Dashboard")

    st.caption(
        f"Welcome back, {full_name}. "
        "Track your job search performance and application progress."
    )

    # ----------------------------------------------
    # FETCH DATA
    # ----------------------------------------------

    applications = get_applications(user_id)

    opportunities = get_opportunities(user_id)

    history = get_status_history(user_id)

    df = prepare_application_data(applications)

    history_df = prepare_history_data(history)

    metrics = calculate_dashboard_metrics(df)

    saved_opportunities = len(opportunities)

    weekly_current, weekly_previous = (
        calculate_weekly_activity(df)
    )

    # ----------------------------------------------
    # PERFORMANCE OVERVIEW
    # ----------------------------------------------

    st.subheader("Performance Overview")

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Total Applications",
        metrics["total"]
    )

    col2.metric(
        "Interview Stage",
        metrics["interviews"]
        + metrics["assessments"]
        + metrics["offers"]
    )

    col3.metric(
        "Offers Received",
        metrics["offers"]
    )

    col4.metric(
        "Saved Opportunities",
        saved_opportunities
    )

    st.divider()

    # ----------------------------------------------
    # CONVERSION METRICS
    # ----------------------------------------------

    st.subheader("Application Conversion Metrics")

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Response Rate",
        f"{metrics['response_rate']:.1f}%"
    )

    col2.metric(
        "Interview-stage Rate",
        f"{metrics['interview_rate']:.1f}%"
    )

    col3.metric(
        "Offer Rate",
        f"{metrics['offer_rate']:.1f}%"
    )

    st.caption(
        "Rates use total applications as the denominator. "
        "Response Rate includes Under Review, Assessment, Interview, "
        "Offer Received and Rejected statuses. "
        "Interview-stage Rate includes Interview, Assessment and Offer Received."
    )

    st.divider()

    # ----------------------------------------------
    # WEEKLY ACTIVITY
    # ----------------------------------------------

    st.subheader("📅 Weekly Job Search Activity")

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Last 7 Days",
        weekly_current,
        delta=weekly_current - weekly_previous,
        help="Applications submitted during the latest seven days."
    )

    col2.metric(
        "Previous 7 Days",
        weekly_previous
    )

    if weekly_previous > 0:

        weekly_change = (
            (weekly_current - weekly_previous)
            / weekly_previous
        ) * 100

        weekly_change_text = f"{weekly_change:+.1f}%"

    elif weekly_current > 0:

        weekly_change_text = "New activity"

    else:

        weekly_change_text = "0%"

    col3.metric(
        "Weekly Change",
        weekly_change_text
    )

    st.caption(
        "Weekly comparison is based on application submission dates."
    )

    st.divider()

    # ----------------------------------------------
    # SMART FOLLOW-UP OVERVIEW
    # ----------------------------------------------

    render_dashboard_followups(user_id)

    # ----------------------------------------------
    # EMPTY STATE
    # ----------------------------------------------

    if df.empty:

        st.info(
            "Your dashboard is ready. Add your first job application "
            "to start seeing performance insights."
        )

        st.subheader("Getting Started")

        st.write(
            "1. Add your job applications."
        )

        st.write(
            "2. Explore opportunities and save relevant jobs."
        )

        st.write(
            "3. Update application statuses as you receive responses."
        )

        st.write(
            "4. Monitor your performance from this dashboard."
        )

        return

    # ----------------------------------------------
    # APPLICATION STATUS BREAKDOWN
    # ----------------------------------------------

    st.subheader("Application Status Breakdown")

    status_data = pd.DataFrame({
        "Status": [
            "Applied",
            "Under Review",
            "Interview",
            "Assessment",
            "Offer Received",
            "Rejected",
            "Withdrawn"
        ],
        "Count": [
            metrics["applied"],
            metrics["under_review"],
            metrics["interviews"],
            metrics["assessments"],
            metrics["offers"],
            metrics["rejected"],
            metrics["withdrawn"]
        ]
    })

    status_data = status_data[
        status_data["Count"] > 0
    ]

    col1, col2 = st.columns(2)

    with col1:

        fig = px.pie(
            status_data,
            names="Status",
            values="Count",
            hole=0.55,
            title="Application Distribution"
        )

        fig.update_layout(
            height=350,
            legend_title_text="Status"
        )

        st.plotly_chart(
            fig,
            use_container_width=True
        )

    with col2:

        fig = px.bar(
            status_data,
            x="Status",
            y="Count",
            title="Applications by Status",
            text="Count"
        )

        fig.update_layout(
            height=350,
            xaxis_title="Application Status",
            yaxis_title="Number of Applications"
        )

        st.plotly_chart(
            fig,
            use_container_width=True
        )

    st.divider()

    # ----------------------------------------------
    # MONTHLY APPLICATION ACTIVITY
    # ----------------------------------------------

    st.subheader("📈 Monthly Application Activity")

    monthly_df = df.dropna(
        subset=["application_date"]
    ).copy()

    if not monthly_df.empty:

        monthly_df["Month"] = (
            monthly_df["application_date"]
            .dt.to_period("M")
            .astype(str)
        )

        monthly = (
            monthly_df.groupby("Month")
            .size()
            .reset_index(name="Applications")
            .sort_values("Month")
        )

        fig = px.line(
            monthly,
            x="Month",
            y="Applications",
            markers=True,
            title="Applications Submitted Over Time"
        )

        fig.update_layout(
            height=350,
            xaxis_title="Month",
            yaxis_title="Applications"
        )

        st.plotly_chart(
            fig,
            use_container_width=True
        )

    else:

        st.info(
            "Monthly activity will appear when valid application dates are available."
        )

    st.divider()

    # ----------------------------------------------
    # COMPANY INSIGHTS
    # ----------------------------------------------

    st.subheader("🏢 Company-wise Activity")

    if "company_name" in df.columns:

        company_data = (
            df.groupby("company_name")
            .size()
            .reset_index(name="Applications")
            .sort_values(
                "Applications",
                ascending=False
            )
            .head(10)
        )

        fig = px.bar(
            company_data,
            x="Applications",
            y="company_name",
            orientation="h",
            title="Top 10 Companies by Applications",
            text="Applications"
        )

        fig.update_layout(
            height=400,
            yaxis_title="Company",
            xaxis_title="Applications",
            yaxis={
                "categoryorder": "total ascending"
            }
        )

        st.plotly_chart(
            fig,
            use_container_width=True
        )

    st.divider()

    # ----------------------------------------------
    # RECENT APPLICATION ACTIVITY
    # ----------------------------------------------

    st.subheader("🕒 Recent Application Activity")

    if not history_df.empty:

        recent = history_df.sort_values(
            "changed_at",
            ascending=False
        ).head(10).copy()

        if "changed_at" in recent.columns:

            recent["Date & Time"] = (
                recent["changed_at"].dt.strftime(
                    "%d %b %Y, %I:%M %p"
                )
            )

        if "old_status" in recent.columns:

            recent["Previous Status"] = (
                recent["old_status"].fillna("New Application")
            )

        display_columns = [
            column for column in [
                "company_name",
                "job_title",
                "Previous Status",
                "new_status",
                "Date & Time"
            ]
            if column in recent.columns
        ]

        recent_view = recent[
            display_columns
        ].copy()

        recent_view.columns = [
            column.replace("_", " ").title()
            for column in recent_view.columns
        ]

        st.dataframe(
            recent_view,
            use_container_width=True,
            hide_index=True
        )

    else:

        st.info(
            "Application activity will appear here as you add applications "
            "and update their statuses."
        )

    st.divider()

    # ----------------------------------------------
    # RECENT APPLICATIONS
    # ----------------------------------------------

    st.subheader("📋 Recent Applications")

    recent_apps = df.copy()

    recent_apps = recent_apps.sort_values(
        "application_date",
        ascending=False,
        na_position="last"
    )

    display_columns = [
        column for column in [
            "company_name",
            "job_title",
            "location",
            "application_date",
            "status"
        ]
        if column in recent_apps.columns
    ]

    recent_view = recent_apps[
        display_columns
    ].head(8).copy()

    if "application_date" in recent_view.columns:

        recent_view["application_date"] = (
            recent_view["application_date"].dt.strftime(
                "%d %b %Y"
            )
        )

    recent_view.columns = [
        column.replace("_", " ").title()
        for column in recent_view.columns
    ]

    st.dataframe(
        recent_view,
        use_container_width=True,
        hide_index=True
    )

    st.divider()

    # ----------------------------------------------
    # SMART PERFORMANCE INSIGHTS
    # ----------------------------------------------

    st.subheader("💡 Smart Performance Insights")

    insights = generate_dashboard_insights(
        metrics,
        weekly_current,
        weekly_previous
    )

    for insight in insights:

        st.info(insight)

    st.caption(
        "Dashboard insights are generated from your saved application "
        "records and recorded status history."
    )
