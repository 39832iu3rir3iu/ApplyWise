
import streamlit as st
import pandas as pd
import plotly.express as px

from modules.applications import get_applications
from database.db_manager import get_status_history
from modules.followups import get_followups


# ==========================================================
# CONSTANTS
# ==========================================================

RESPONSE_STATUSES = [
    "Under Review",
    "Assessment",
    "Interview",
    "Offer Received",
    "Rejected"
]

PIPELINE_STAGES = [
    "Applied",
    "Under Review",
    "Assessment",
    "Interview",
    "Offer Received"
]


# ==========================================================
# ANALYTICS DATA PREPARATION
# ==========================================================

def prepare_analytics_data(applications):

    df = pd.DataFrame([dict(a) for a in applications])

    required_columns = [
        "id",
        "company_name",
        "job_title",
        "application_date",
        "status",
        "job_type",
        "location"
    ]

    for column in required_columns:
        if column not in df.columns:
            df[column] = None

    if df.empty:
        return df

    df["application_date"] = pd.to_datetime(
        df["application_date"],
        errors="coerce"
    )

    df["status"] = (
        df["status"]
        .fillna("Unknown")
        .astype(str)
        .str.strip()
    )

    df["company_name"] = (
        df["company_name"]
        .fillna("Unknown Company")
        .astype(str)
    )

    df["job_title"] = (
        df["job_title"]
        .fillna("Unknown Role")
        .astype(str)
    )

    df["job_type"] = (
        df["job_type"]
        .fillna("Not Specified")
        .astype(str)
    )

    df["location"] = (
        df["location"]
        .fillna("Not Specified")
        .astype(str)
    )

    return df


# ==========================================================
# HISTORY DATA PREPARATION
# ==========================================================

def prepare_pipeline_history(user_id):

    history = get_status_history(user_id)

    history_df = pd.DataFrame(
        [dict(row) for row in history]
    )

    required_columns = [
        "application_id",
        "old_status",
        "new_status",
        "changed_at",
        "company_name"
    ]

    for column in required_columns:

        if column not in history_df.columns:
            history_df[column] = None

    if history_df.empty:
        return history_df

    history_df["old_status"] = (
        history_df["old_status"]
        .fillna("")
        .astype(str)
        .str.strip()
    )

    history_df["new_status"] = (
        history_df["new_status"]
        .fillna("")
        .astype(str)
        .str.strip()
    )

    history_df["changed_at"] = pd.to_datetime(
        history_df["changed_at"],
        errors="coerce"
    )

    history_df["application_id"] = (
        history_df["application_id"].astype(str)
    )

    return history_df


# ==========================================================
# CALCULATE PERFORMANCE METRICS
# ==========================================================

def calculate_metrics(df):

    total = len(df)

    interviews = int(
        (df["status"] == "Interview").sum()
    )

    offers = int(
        (df["status"] == "Offer Received").sum()
    )

    rejected = int(
        (df["status"] == "Rejected").sum()
    )

    applied = int(
        (df["status"] == "Applied").sum()
    )

    under_review = int(
        (df["status"] == "Under Review").sum()
    )

    assessments = int(
        (df["status"] == "Assessment").sum()
    )

    withdrawn = int(
        (df["status"] == "Withdrawn").sum()
    )

    responses = int(
        df["status"].isin(RESPONSE_STATUSES).sum()
    )

    interview_rate = (
        interviews / total * 100 if total else 0
    )

    offer_rate = (
        offers / total * 100 if total else 0
    )

    response_rate = (
        responses / total * 100 if total else 0
    )

    rejection_rate = (
        rejected / total * 100 if total else 0
    )

    return {
        "total": total,
        "interviews": interviews,
        "offers": offers,
        "rejected": rejected,
        "applied": applied,
        "under_review": under_review,
        "assessments": assessments,
        "withdrawn": withdrawn,
        "responses": responses,
        "interview_rate": interview_rate,
        "offer_rate": offer_rate,
        "response_rate": response_rate,
        "rejection_rate": rejection_rate
    }


# ==========================================================
# STATUS DISTRIBUTION
# ==========================================================

def render_status_distribution(df):

    st.subheader("Application Status Distribution")

    status_data = (
        df["status"]
        .value_counts()
        .reset_index()
    )

    status_data.columns = ["Status", "Count"]

    fig = px.pie(
        status_data,
        names="Status",
        values="Count",
        hole=0.55,
        title="Applications by Status"
    )

    fig.update_layout(
        legend_title="Application Status"
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )


# ==========================================================
# APPLICATION PIPELINE
# ==========================================================

def render_application_pipeline(df):

    st.subheader("Current Application Pipeline")

    pipeline_order = [
        "Applied",
        "Under Review",
        "Assessment",
        "Interview",
        "Offer Received",
        "Rejected",
        "Withdrawn"
    ]

    pipeline = (
        df["status"]
        .value_counts()
        .reindex(pipeline_order, fill_value=0)
        .reset_index()
    )

    pipeline.columns = [
        "Stage",
        "Applications"
    ]

    col1, col2 = st.columns([1.5, 1])

    with col1:

        fig = px.bar(
            pipeline,
            x="Stage",
            y="Applications",
            text_auto=True,
            title="Applications Across Current Stages"
        )

        st.plotly_chart(
            fig,
            use_container_width=True
        )

    with col2:

        st.markdown("**Pipeline Breakdown**")

        st.dataframe(
            pipeline,
            use_container_width=True,
            hide_index=True
        )


# ==========================================================
# HISTORICAL CONVERSION FUNNEL
# ==========================================================

def render_conversion_funnel(user_id):

    st.subheader("Historical Conversion Funnel")

    history_df = prepare_pipeline_history(user_id)

    if history_df.empty:

        st.info(
            "Historical stage progression is not available yet. "
            "Update application statuses to build your history."
        )

        return

    history_df = history_df.dropna(
        subset=["application_id"]
    ).copy()

    if history_df.empty:
        st.info("No valid application history records found.")
        return

    reached_counts = {}

    for stage in PIPELINE_STAGES:

        reached = history_df[
            (history_df["new_status"] == stage)
            |
            (history_df["old_status"] == stage)
        ]

        reached_counts[stage] = (
            reached["application_id"].nunique()
        )

    funnel_data = pd.DataFrame({
        "Stage": PIPELINE_STAGES,
        "Applications": [
            reached_counts[stage]
            for stage in PIPELINE_STAGES
        ]
    })

    fig = px.funnel(
        funnel_data,
        x="Applications",
        y="Stage",
        title="Recorded Recruitment Stage Progression"
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )

    # Exact adjacent recorded transitions.
    transition_rows = []

    for index in range(len(PIPELINE_STAGES) - 1):

        current_stage = PIPELINE_STAGES[index]
        next_stage = PIPELINE_STAGES[index + 1]

        source_count = reached_counts[current_stage]

        transition_count = history_df[
            (history_df["old_status"] == current_stage)
            &
            (history_df["new_status"] == next_stage)
        ]["application_id"].nunique()

        conversion_rate = (
            transition_count / source_count * 100
            if source_count > 0
            else 0
        )

        transition_rows.append({
            "From Stage": current_stage,
            "To Stage": next_stage,
            "Recorded Transitions": transition_count,
            "Previous Stage Applications": source_count,
            "Transition Rate": round(conversion_rate, 1)
        })

    transition_df = pd.DataFrame(transition_rows)

    st.markdown("**Stage-to-Stage Transition Analysis**")

    st.dataframe(
        transition_df,
        use_container_width=True,
        hide_index=True
    )

    total_tracked = history_df[
        "application_id"
    ].nunique()

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Applications With History",
        total_tracked
    )

    col2.metric(
        "Reached Interview",
        reached_counts["Interview"]
    )

    col3.metric(
        "Reached Offer",
        reached_counts["Offer Received"]
    )

    st.caption(
        "Funnel figures count applications with recorded stage "
        "history. Transition rates count exact adjacent status "
        "changes, not every application that later reached a stage."
    )


# ==========================================================
# MONTHLY APPLICATION TRENDS
# ==========================================================

def render_monthly_trends(df):

    st.subheader("Monthly Application Trends")

    valid_dates = df.dropna(
        subset=["application_date"]
    ).copy()

    if valid_dates.empty:

        st.info("No valid application dates available.")

        return

    monthly = (
        valid_dates
        .assign(
            Month=valid_dates[
                "application_date"
            ].dt.strftime("%Y-%m")
        )
        .groupby("Month")
        .size()
        .reset_index(name="Applications")
        .sort_values("Month")
    )

    fig = px.bar(
        monthly,
        x="Month",
        y="Applications",
        text_auto=True,
        title="Monthly Application Activity"
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )

    if len(monthly) >= 2:

        latest = int(
            monthly.iloc[-1]["Applications"]
        )

        previous = int(
            monthly.iloc[-2]["Applications"]
        )

        difference = latest - previous

        if difference > 0:

            st.success(
                f"Applications increased by {difference} "
                "compared with the previous recorded month."
            )

        elif difference < 0:

            st.info(
                f"Applications decreased by {abs(difference)} "
                "compared with the previous recorded month."
            )

        else:

            st.info(
                "Application activity remained unchanged "
                "compared with the previous recorded month."
            )


# ==========================================================
# COMPANY PERFORMANCE
# ==========================================================

def render_company_analysis(df):

    st.subheader("Company-wise Application Analysis")

    company_data = (
        df.groupby("company_name")
        .agg(
            Applications=("company_name", "count"),
            Interviews=(
                "status",
                lambda x: (x == "Interview").sum()
            ),
            Offers=(
                "status",
                lambda x: (x == "Offer Received").sum()
            ),
            Rejections=(
                "status",
                lambda x: (x == "Rejected").sum()
            )
        )
        .reset_index()
        .sort_values(
            "Applications",
            ascending=False
        )
    )

    fig = px.bar(
        company_data.head(10),
        x="company_name",
        y="Applications",
        text_auto=True,
        title="Top 10 Companies by Application Count"
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )

    st.markdown("**Company Performance Records**")

    st.dataframe(
        company_data,
        use_container_width=True,
        hide_index=True
    )


# ==========================================================
# RECRUITMENT INTELLIGENCE
# ==========================================================

def render_recruitment_intelligence(user_id, df):

    st.subheader("Recruitment Intelligence")

    history_df = prepare_pipeline_history(user_id)

    if history_df.empty:

        st.info(
            "Company response intelligence will appear "
            "after application status history is recorded."
        )

        return

    if "id" not in df.columns:

        st.warning(
            "Application IDs are unavailable for response analysis."
        )

        return

    response_history = history_df[
        history_df["new_status"].isin(RESPONSE_STATUSES)
    ].copy()

    response_history = response_history.dropna(
        subset=["changed_at"]
    )

    response_history = response_history.sort_values(
        "changed_at"
    )

    first_response = (
        response_history
        .drop_duplicates(
            subset=["application_id"],
            keep="first"
        )
        .copy()
    )

    application_dates = df[
        ["id", "application_date", "company_name"]
    ].copy()

    application_dates = application_dates.rename(
        columns={
            "id": "application_id",
            "company_name": "application_company"
        }
    )

    application_dates["application_id"] = (
        application_dates["application_id"].astype(str)
    )

    first_response = first_response.merge(
        application_dates,
        on="application_id",
        how="inner"
    )

    first_response["response_days"] = (
        first_response["changed_at"]
        - first_response["application_date"]
    ).dt.total_seconds() / 86400

    first_response = first_response[
        first_response["response_days"].notna()
        &
        (first_response["response_days"] >= 0)
    ].copy()

    applications_with_response = (
        first_response["application_id"].nunique()
    )

    average_response_days = (
        first_response["response_days"].mean()
        if not first_response.empty
        else None
    )

    median_response_days = (
        first_response["response_days"].median()
        if not first_response.empty
        else None
    )

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Applications With Tracked Response",
        applications_with_response
    )

    col2.metric(
        "Average Response Time",
        f"{average_response_days:.1f} days"
        if average_response_days is not None
        else "N/A"
    )

    col3.metric(
        "Median Response Time",
        f"{median_response_days:.1f} days"
        if median_response_days is not None
        else "N/A"
    )

    st.caption(
        "Response time is calculated from application date "
        "to the first recorded response status."
    )

    st.divider()

    st.markdown("**Company-wise Response Time**")

    if first_response.empty:

        st.info(
            "No valid response-time records are available yet."
        )

    else:

        company_response = (
            first_response
            .groupby("application_company")
            .agg(
                Responses=("application_id", "nunique"),
                Average_Days=("response_days", "mean"),
                Median_Days=("response_days", "median")
            )
            .reset_index()
            .sort_values(
                "Responses",
                ascending=False
            )
        )

        company_response["Average_Days"] = (
            company_response["Average_Days"].round(1)
        )

        company_response["Median_Days"] = (
            company_response["Median_Days"].round(1)
        )

        fig = px.bar(
            company_response.head(10),
            x="application_company",
            y="Average_Days",
            text_auto=True,
            title="Average First Response Time by Company"
        )

        st.plotly_chart(
            fig,
            use_container_width=True
        )

        st.dataframe(
            company_response.rename(
                columns={
                    "application_company": "Company",
                    "Responses": "Tracked Responses",
                    "Average_Days": "Average Days",
                    "Median_Days": "Median Days"
                }
            ),
            use_container_width=True,
            hide_index=True
        )

    st.divider()

    st.markdown("**Company-wise Current Outcomes**")

    company_outcomes = (
        df.groupby("company_name")
        .agg(
            Applications=("company_name", "count"),
            Interviews=(
                "status",
                lambda x: (x == "Interview").sum()
            ),
            Offers=(
                "status",
                lambda x: (x == "Offer Received").sum()
            ),
            Rejections=(
                "status",
                lambda x: (x == "Rejected").sum()
            )
        )
        .reset_index()
    )

    company_outcomes["Interview Rate (%)"] = (
        company_outcomes["Interviews"]
        / company_outcomes["Applications"]
        * 100
    ).round(1)

    company_outcomes["Offer Rate (%)"] = (
        company_outcomes["Offers"]
        / company_outcomes["Applications"]
        * 100
    ).round(1)

    st.dataframe(
        company_outcomes,
        use_container_width=True,
        hide_index=True
    )

    st.caption(
        "Current outcomes represent the latest saved application "
        "status, not all historical stages reached."
    )


# ==========================================================
# JOB TYPE ANALYSIS
# ==========================================================

def render_job_type_analysis(df):

    st.subheader("Job Type Analysis")

    job_data = (
        df.groupby("job_type")
        .size()
        .reset_index(name="Applications")
        .sort_values(
            "Applications",
            ascending=False
        )
    )

    if job_data.empty:

        st.info("No job type information available.")

        return

    fig = px.bar(
        job_data,
        x="job_type",
        y="Applications",
        text_auto=True,
        title="Applications by Job Type"
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )


# ==========================================================
# LOCATION ANALYSIS
# ==========================================================

def render_location_analysis(df):

    st.subheader("Location-wise Application Analysis")

    location_data = (
        df.groupby("location")
        .size()
        .reset_index(name="Applications")
        .sort_values(
            "Applications",
            ascending=False
        )
    )

    if location_data.empty:

        st.info("No location information available.")

        return

    fig = px.bar(
        location_data.head(10),
        x="location",
        y="Applications",
        text_auto=True,
        title="Top Locations by Application Count"
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )


# ==========================================================
# FOLLOW-UP EFFECTIVENESS
# ==========================================================

def render_followup_effectiveness(user_id):

    st.subheader("Follow-up Effectiveness Analysis")

    followups = get_followups(user_id)

    if not followups:

        st.info(
            "No follow-up records available. "
            "Schedule follow-ups to start tracking activity."
        )

        return

    followup_df = pd.DataFrame(
        [dict(item) for item in followups]
    )

    required_columns = [
        "id",
        "application_id",
        "followup_date",
        "status",
        "company_name",
        "job_title"
    ]

    for column in required_columns:

        if column not in followup_df.columns:
            followup_df[column] = None

    followup_df["followup_date"] = pd.to_datetime(
        followup_df["followup_date"],
        errors="coerce"
    )

    followup_df["status"] = (
        followup_df["status"]
        .fillna("Pending")
        .astype(str)
        .str.strip()
    )

    today = pd.Timestamp.today().normalize()

    completed = followup_df[
        followup_df["status"] == "Completed"
    ]

    pending = followup_df[
        followup_df["status"] == "Pending"
    ]

    overdue = pending[
        pending["followup_date"].notna()
        &
        (pending["followup_date"] < today)
    ]

    due_today = pending[
        pending["followup_date"].notna()
        &
        (pending["followup_date"] == today)
    ]

    total = len(followup_df)

    completion_rate = (
        len(completed) / total * 100
        if total else 0
    )

    # ------------------------------------------------------
    # FOLLOW-UP OVERVIEW
    # ------------------------------------------------------

    c1, c2, c3, c4 = st.columns(4)

    c1.metric(
        "Total Follow-ups",
        total
    )

    c2.metric(
        "Completed",
        len(completed)
    )

    c3.metric(
        "Pending",
        len(pending)
    )

    c4.metric(
        "Overdue",
        len(overdue)
    )

    st.metric(
        "Follow-up Completion Rate",
        f"{completion_rate:.1f}%"
    )

    st.divider()

    # ------------------------------------------------------
    # FOLLOW-UP STATUS DISTRIBUTION
    # ------------------------------------------------------

    st.markdown("**Follow-up Status Distribution**")

    status_data = (
        followup_df["status"]
        .value_counts()
        .reset_index()
    )

    status_data.columns = [
        "Status",
        "Count"
    ]

    fig = px.pie(
        status_data,
        names="Status",
        values="Count",
        hole=0.5,
        title="Completed vs Pending Follow-ups"
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )

    st.divider()

    # ------------------------------------------------------
    # FOLLOW-UP ACTIVITY BY COMPANY
    # ------------------------------------------------------

    st.markdown("**Follow-up Activity by Company**")

    company_followups = (
        followup_df
        .groupby("company_name", dropna=False)
        .agg(
            Total_Followups=("id", "count"),
            Completed=(
                "status",
                lambda x: (x == "Completed").sum()
            ),
            Pending=(
                "status",
                lambda x: (x == "Pending").sum()
            )
        )
        .reset_index()
        .sort_values(
            "Total_Followups",
            ascending=False
        )
    )

    company_followups["company_name"] = (
        company_followups["company_name"]
        .fillna("Unknown Company")
    )

    st.dataframe(
        company_followups.rename(
            columns={
                "company_name": "Company",
                "Total_Followups": "Total Follow-ups"
            }
        ),
        use_container_width=True,
        hide_index=True
    )

    st.divider()

    # ------------------------------------------------------
    # PENDING FOLLOW-UP RECORDS
    # ------------------------------------------------------

    st.markdown("**Pending Follow-up Records**")

    pending_display = pending[
        [
            "company_name",
            "job_title",
            "followup_date",
            "status"
        ]
    ].copy()

    pending_display["followup_date"] = (
        pending_display["followup_date"]
        .dt.strftime("%d %b %Y")
    )

    pending_display = pending_display.rename(
        columns={
            "company_name": "Company",
            "job_title": "Job Role",
            "followup_date": "Follow-up Date",
            "status": "Status"
        }
    )

    if pending_display.empty:

        st.success("No pending follow-ups.")

    else:

        st.dataframe(
            pending_display,
            use_container_width=True,
            hide_index=True
        )

    # ------------------------------------------------------
    # FOLLOW-UP INSIGHTS
    # ------------------------------------------------------

    st.markdown("**Follow-up Insights**")

    if len(overdue) > 0:

        st.warning(
            f"You have {len(overdue)} overdue follow-up(s). "
            "Review and update their status."
        )

    elif len(due_today) > 0:

        st.info(
            f"You have {len(due_today)} follow-up(s) due today."
        )

    elif len(pending) > 0:

        st.info(
            "You have pending follow-ups. "
            "Keep your application tracking updated."
        )

    else:

        st.success(
            "All recorded follow-ups are completed."
        )

    st.caption(
        "Follow-up completion is based on the saved Pending "
        "and Completed statuses. This data does not establish "
        "whether a follow-up caused an employer response."
    )


# ==========================================================
# SMART PERFORMANCE INSIGHTS
# ==========================================================

def render_performance_insights(metrics, df):

    st.subheader("Smart Performance Insights")

    total = metrics["total"]
    interviews = metrics["interviews"]
    offers = metrics["offers"]
    responses = metrics["responses"]

    if total == 0:

        st.info("Not enough data to generate insights.")

        return

    col1, col2 = st.columns(2)

    with col1:

        if metrics["response_rate"] >= 50:

            st.success(
                "Good response activity: At least half "
                "of your recorded applications have received "
                "a tracked response."
            )

        elif responses > 0:

            st.info(
                "Some applications have received responses. "
                "Continue tracking their progress."
            )

        else:

            st.warning(
                "No tracked responses yet. Review your "
                "application targeting and follow-up activity."
            )

        if interviews > 0:

            st.success(
                f"You have reached the interview stage "
                f"in {interviews} application(s)."
            )

        else:

            st.info(
                "No interview-stage applications recorded yet."
            )

    with col2:

        if offers > 0:

            st.success(
                f"You have recorded {offers} offer(s)."
            )

        else:

            st.info(
                "No offers recorded yet."
            )

        top_company = (
            df["company_name"]
            .value_counts()
            .index[0]
        )

        st.info(
            f"Most frequently applied company: {top_company}"
        )

    st.caption(
        "Insights are based on the application records "
        "and statuses currently saved in ApplyWise."
    )


# ==========================================================
# APPLICATION RECORDS
# ==========================================================

def render_application_records(df):

    st.subheader("Application Records")

    search = st.text_input(
        "Search Company or Job Role",
        placeholder="Enter company name or job title..."
    )

    filtered = df.copy()

    if search:

        mask = (
            filtered["company_name"].str.contains(
                search,
                case=False,
                na=False
            )
            |
            filtered["job_title"].str.contains(
                search,
                case=False,
                na=False
            )
        )

        filtered = filtered[mask]

    display_columns = [
        "company_name",
        "job_title",
        "application_date",
        "status",
        "job_type",
        "location"
    ]

    display = filtered[display_columns].copy()

    display["application_date"] = (
        display["application_date"]
        .dt.strftime("%d %b %Y")
    )

    display.columns = [
        "Company",
        "Job Title",
        "Application Date",
        "Status",
        "Job Type",
        "Location"
    ]

    st.dataframe(
        display,
        use_container_width=True,
        hide_index=True
    )

    st.caption(
        f"Showing {len(display)} of {len(df)} application records."
    )


# ==========================================================
# MAIN ANALYTICS PAGE
# ==========================================================

def render_analytics(user_id):

    st.title("Application Analytics")

    st.caption(
        "Understand your job search performance "
        "through application data and visual insights."
    )

    applications = get_applications(user_id)

    if not applications:

        st.info(
            "No application data available. "
            "Add applications to view analytics."
        )

        return

    df = prepare_analytics_data(applications)

    metrics = calculate_metrics(df)

    # ------------------------------------------------------
    # PERFORMANCE OVERVIEW
    # ------------------------------------------------------

    st.subheader("Performance Overview")

    c1, c2, c3, c4 = st.columns(4)

    c1.metric(
        "Total Applications",
        metrics["total"]
    )

    c2.metric(
        "Interviews",
        metrics["interviews"]
    )

    c3.metric(
        "Offers",
        metrics["offers"]
    )

    c4.metric(
        "Rejected",
        metrics["rejected"]
    )

    st.divider()

    # ------------------------------------------------------
    # CONVERSION METRICS
    # ------------------------------------------------------

    st.subheader("Application Conversion Metrics")

    c1, c2, c3, c4 = st.columns(4)

    c1.metric(
        "Response Rate",
        f"{metrics['response_rate']:.1f}%"
    )

    c2.metric(
        "Interview Rate",
        f"{metrics['interview_rate']:.1f}%"
    )

    c3.metric(
        "Offer Rate",
        f"{metrics['offer_rate']:.1f}%"
    )

    c4.metric(
        "Rejection Rate",
        f"{metrics['rejection_rate']:.1f}%"
    )

    st.caption(
        "All rates use total recorded applications as the "
        "denominator. Response rate counts Under Review, "
        "Assessment, Interview, Offer Received and Rejected."
    )

    st.divider()

    # ------------------------------------------------------
    # STATUS DISTRIBUTION
    # ------------------------------------------------------

    render_status_distribution(df)

    st.divider()

    # ------------------------------------------------------
    # APPLICATION PIPELINE
    # ------------------------------------------------------

    render_application_pipeline(df)

    st.divider()

    # ------------------------------------------------------
    # HISTORICAL CONVERSION FUNNEL
    # ------------------------------------------------------

    render_conversion_funnel(user_id)

    st.divider()

    # ------------------------------------------------------
    # MONTHLY TRENDS
    # ------------------------------------------------------

    render_monthly_trends(df)

    st.divider()

    # ------------------------------------------------------
    # COMPANY ANALYSIS
    # ------------------------------------------------------

    render_company_analysis(df)

    st.divider()

    # ------------------------------------------------------
    # RECRUITMENT INTELLIGENCE
    # ------------------------------------------------------

    render_recruitment_intelligence(
        user_id,
        df
    )

    st.divider()

    # ------------------------------------------------------
    # JOB TYPE AND LOCATION
    # ------------------------------------------------------

    col1, col2 = st.columns(2)

    with col1:
        render_job_type_analysis(df)

    with col2:
        render_location_analysis(df)

    st.divider()

    # ------------------------------------------------------
    # FOLLOW-UP EFFECTIVENESS
    # ------------------------------------------------------

    render_followup_effectiveness(user_id)

    st.divider()

    # ------------------------------------------------------
    # SMART INSIGHTS
    # ------------------------------------------------------

    render_performance_insights(
        metrics,
        df
    )

    st.divider()

    # ------------------------------------------------------
    # APPLICATION RECORDS
    # ------------------------------------------------------

    render_application_records(df)
