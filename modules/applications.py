
import streamlit as st
import pandas as pd

from datetime import date, datetime
from urllib.parse import urlparse

from database.db_manager import (
    get_connection,
    add_status_history,
    get_status_history
)


STATUSES = [
    "Applied",
    "Under Review",
    "Interview",
    "Assessment",
    "Offer Received",
    "Rejected",
    "Withdrawn"
]

JOB_TYPES = [
    "Full-time",
    "Internship",
    "Part-time",
    "Remote",
    "Contract"
]


# --------------------------------------------------
# VALIDATION HELPERS
# --------------------------------------------------

def validate_application(
    user_id,
    company,
    role,
    location,
    job_type,
    application_date,
    status,
    job_url,
    notes,
    exclude_application_id=None
):
    """
    Validate application fields and check duplicate job URLs.
    Raises ValueError when validation fails.
    """

    company = str(company or "").strip()
    role = str(role or "").strip()
    location = str(location or "").strip()
    job_url = str(job_url or "").strip()
    notes = str(notes or "").strip()

    if not company:
        raise ValueError("Company name is required.")

    if not role:
        raise ValueError("Job title is required.")

    if len(company) > 150:
        raise ValueError("Company name cannot exceed 150 characters.")

    if len(role) > 150:
        raise ValueError("Job title cannot exceed 150 characters.")

    if len(location) > 150:
        raise ValueError("Location cannot exceed 150 characters.")

    if job_type not in JOB_TYPES:
        raise ValueError("Please select a valid job type.")

    if status not in STATUSES:
        raise ValueError("Please select a valid application status.")

    if isinstance(application_date, datetime):
        application_date = application_date.date()

    if not isinstance(application_date, date):
        raise ValueError("Please provide a valid application date.")

    if application_date > date.today():
        raise ValueError("Application date cannot be in the future.")

    if len(job_url) > 2000:
        raise ValueError("Job URL is too long.")

    if job_url:

        parsed_url = urlparse(job_url)

        if (
            parsed_url.scheme.lower() not in ["http", "https"]
            or not parsed_url.netloc
            or "." not in parsed_url.hostname
        ):
            raise ValueError(
                "Invalid job URL. Enter a valid HTTP or HTTPS URL."
            )

    if len(notes) > 5000:
        raise ValueError("Notes cannot exceed 5000 characters.")

    # Check duplicate URL for the same user.
    if job_url:

        with get_connection() as conn:

            if exclude_application_id is None:

                duplicate = conn.execute(
                    """
                    SELECT id
                    FROM applications
                    WHERE user_id = ?
                    AND LOWER(TRIM(job_url)) = LOWER(?)
                    AND TRIM(job_url) != ''
                    LIMIT 1
                    """,
                    (user_id, job_url)
                ).fetchone()

            else:

                duplicate = conn.execute(
                    """
                    SELECT id
                    FROM applications
                    WHERE user_id = ?
                    AND LOWER(TRIM(job_url)) = LOWER(?)
                    AND TRIM(job_url) != ''
                    AND id != ?
                    LIMIT 1
                    """,
                    (
                        user_id,
                        job_url,
                        exclude_application_id
                    )
                ).fetchone()

            if duplicate:
                raise ValueError(
                    "This job URL is already present in your applications."
                )

    return {
        "company": company,
        "role": role,
        "location": location,
        "job_type": job_type,
        "application_date": application_date,
        "status": status,
        "job_url": job_url,
        "notes": notes
    }


# --------------------------------------------------
# ADD APPLICATION
# --------------------------------------------------

def add_application(
    user_id, company, role, location,
    job_type, application_date, status,
    job_url, notes
):

    data = validate_application(
        user_id,
        company,
        role,
        location,
        job_type,
        application_date,
        status,
        job_url,
        notes
    )

    with get_connection() as conn:

        cursor = conn.execute(
            """
            INSERT INTO applications
            (
                user_id, company_name, job_title, location,
                job_type, application_date, status,
                job_url, notes
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                data["company"],
                data["role"],
                data["location"],
                data["job_type"],
                data["application_date"].isoformat(),
                data["status"],
                data["job_url"],
                data["notes"]
            )
        )

        application_id = cursor.lastrowid
        conn.commit()

    add_status_history(
        user_id,
        application_id,
        None,
        data["status"]
    )

    return application_id


# --------------------------------------------------
# GET APPLICATIONS
# --------------------------------------------------

def get_applications(user_id):

    with get_connection() as conn:

        rows = conn.execute(
            """
            SELECT *
            FROM applications
            WHERE user_id = ?
            ORDER BY application_date DESC, id DESC
            """,
            (user_id,)
        ).fetchall()

    return [dict(row) for row in rows]


# --------------------------------------------------
# UPDATE APPLICATION
# --------------------------------------------------

def update_application(
    application_id, user_id, company,
    role, location, job_type,
    application_date, status,
    job_url, notes
):

    data = validate_application(
        user_id,
        company,
        role,
        location,
        job_type,
        application_date,
        status,
        job_url,
        notes,
        exclude_application_id=application_id
    )

    with get_connection() as conn:

        existing = conn.execute(
            """
            SELECT status
            FROM applications
            WHERE id = ? AND user_id = ?
            """,
            (application_id, user_id)
        ).fetchone()

        if existing is None:
            return False

        old_status = existing["status"]

        conn.execute(
            """
            UPDATE applications
            SET company_name = ?,
                job_title = ?,
                location = ?,
                job_type = ?,
                application_date = ?,
                status = ?,
                job_url = ?,
                notes = ?
            WHERE id = ? AND user_id = ?
            """,
            (
                data["company"],
                data["role"],
                data["location"],
                data["job_type"],
                data["application_date"].isoformat(),
                data["status"],
                data["job_url"],
                data["notes"],
                application_id,
                user_id
            )
        )

        conn.commit()

    if old_status != data["status"]:

        add_status_history(
            user_id,
            application_id,
            old_status,
            data["status"]
        )

    return True


# --------------------------------------------------
# DELETE APPLICATION
# --------------------------------------------------

def delete_application(application_id, user_id):

    with get_connection() as conn:

        cursor = conn.execute(
            """
            DELETE FROM applications
            WHERE id = ? AND user_id = ?
            """,
            (application_id, user_id)
        )

        conn.commit()

        return cursor.rowcount > 0


# --------------------------------------------------
# APPLICATION STATUS TIMELINE
# --------------------------------------------------

def render_application_timeline(user_id, application_id):

    history = get_status_history(
        user_id,
        application_id
    )

    if not history:
        st.info("No status history available for this application.")
        return

    st.markdown("#### Application Timeline")

    for entry in history:

        old_status = entry["old_status"]
        new_status = entry["new_status"]
        changed_at = entry["changed_at"]

        if old_status is None:

            message = f"Application created with status: **{new_status}**"
            icon = "🟢"

        else:

            message = (
                f"Status changed from **{old_status}** "
                f"to **{new_status}**"
            )

            icon = "🔄"

        with st.container(border=True):

            col1, col2 = st.columns([1, 5])

            with col1:
                st.markdown(f"### {icon}")

            with col2:
                st.markdown(message)
                st.caption(f"Date & Time: {changed_at}")


# --------------------------------------------------
# COMPLETE STATUS HISTORY
# --------------------------------------------------

def render_complete_status_history(user_id):

    st.subheader("📜 Complete Application Status History")

    history = get_status_history(user_id)

    if not history:

        st.info(
            "No status history available yet. "
            "Your application status changes will appear here."
        )

        return

    history_data = []

    for entry in history:

        old_status = entry["old_status"]

        history_data.append({
            "Company": entry["company_name"],
            "Job Title": entry["job_title"],
            "Previous Status": old_status or "New Application",
            "New Status": entry["new_status"],
            "Changed At": entry["changed_at"]
        })

    history_df = pd.DataFrame(history_data)

    st.dataframe(
        history_df,
        use_container_width=True,
        hide_index=True
    )


# --------------------------------------------------
# ADVANCED APPLICATION INTELLIGENCE
# --------------------------------------------------

def render_application_intelligence(user_id):

    st.subheader("🧠 Advanced Application Intelligence")

    applications = get_applications(user_id)
    history = get_status_history(user_id)

    if not applications:

        st.info("Add applications to generate application intelligence.")
        return

    if not history:

        st.info(
            "Status history is not available yet. "
            "Your application journey will appear here as you track updates."
        )

        return

    app_df = pd.DataFrame(applications)

    history_df = pd.DataFrame(
        [dict(item) for item in history]
    )

    if history_df.empty:

        st.info("No application history available.")
        return

    history_df["changed_at"] = pd.to_datetime(
        history_df["changed_at"],
        errors="coerce"
    )

    app_df["application_date"] = pd.to_datetime(
        app_df["application_date"],
        errors="coerce"
    )

    history_df = history_df.dropna(
        subset=["changed_at"]
    )

    if history_df.empty:

        st.info("No valid history dates available.")
        return

    transitions = history_df[
        history_df["old_status"].notna()
    ].copy()

    # STATUS JOURNEY

    st.markdown("#### 📊 Application Status Journey")

    journey_statuses = [
        "Applied",
        "Under Review",
        "Assessment",
        "Interview",
        "Offer Received",
        "Rejected",
        "Withdrawn"
    ]

    journey_data = []

    for status_name in journey_statuses:

        reached_ids = history_df[
            history_df["new_status"] == status_name
        ]["application_id"].nunique()

        journey_data.append({
            "Status": status_name,
            "Applications": reached_ids
        })

    journey_df = pd.DataFrame(journey_data)

    col1, col2 = st.columns(2)

    with col1:

        st.metric(
            "Applications with tracked history",
            history_df["application_id"].nunique()
        )

    with col2:

        st.metric(
            "Recorded status transitions",
            len(transitions)
        )

    st.bar_chart(
        journey_df.set_index("Status"),
        use_container_width=True
    )

    st.caption(
        "Counts represent applications with a recorded history entry "
        "for each status."
    )

    st.divider()

    # RESPONSE TIME ANALYSIS

    st.markdown("#### ⏱️ Response Time Analysis")

    response_statuses = [
        "Under Review",
        "Assessment",
        "Interview",
        "Offer Received",
        "Rejected"
    ]

    response_events = transitions[
        transitions["new_status"].isin(response_statuses)
    ].copy()

    if not response_events.empty:

        response_events = response_events.sort_values(
            "changed_at"
        )

        first_responses = response_events.drop_duplicates(
            subset=["application_id"],
            keep="first"
        )

        response_df = first_responses[
            ["application_id", "new_status", "changed_at"]
        ].merge(
            app_df[
                [
                    "id",
                    "company_name",
                    "job_title",
                    "application_date"
                ]
            ],
            left_on="application_id",
            right_on="id",
            how="inner"
        )

        response_df["response_days"] = (
            response_df["changed_at"].dt.normalize()
            - response_df["application_date"].dt.normalize()
        ).dt.days

        response_df = response_df[
            response_df["response_days"].notna()
            & (response_df["response_days"] >= 0)
        ].copy()

        if not response_df.empty:

            average_days = response_df["response_days"].mean()
            fastest_days = response_df["response_days"].min()
            slowest_days = response_df["response_days"].max()

            col1, col2, col3 = st.columns(3)

            col1.metric(
                "Average Response Time",
                f"{average_days:.1f} days"
            )

            col2.metric(
                "Fastest Recorded Response",
                f"{int(fastest_days)} days"
            )

            col3.metric(
                "Longest Recorded Response",
                f"{int(slowest_days)} days"
            )

            st.dataframe(
                response_df[
                    [
                        "company_name",
                        "job_title",
                        "new_status",
                        "response_days"
                    ]
                ].rename(columns={
                    "company_name": "Company",
                    "job_title": "Job Title",
                    "new_status": "First Response Status",
                    "response_days": "Response Time (Days)"
                }),
                use_container_width=True,
                hide_index=True
            )

        else:

            st.info(
                "Response-time data is not sufficient yet. "
                "Check that application dates and status-change dates are valid."
            )

    else:

        st.info(
            "Response-time analysis will appear after a tracked application "
            "moves to Under Review, Assessment, Interview, Offer Received or Rejected."
        )

    st.divider()

    # STATUS TRANSITION ANALYSIS

    st.markdown("#### 🔄 Status Transition Analysis")

    if transitions.empty:

        st.info("No status transitions have been recorded yet.")

    else:

        transition_summary = (
            transitions.groupby("new_status")
            .agg(
                Total_Transitions=("id", "count"),
                Unique_Applications=("application_id", "nunique")
            )
            .reset_index()
            .rename(columns={
                "new_status": "New Status",
                "Total_Transitions": "Total Transitions",
                "Unique_Applications": "Unique Applications"
            })
            .sort_values(
                "Unique Applications",
                ascending=False
            )
        )

        st.dataframe(
            transition_summary,
            use_container_width=True,
            hide_index=True
        )

    st.divider()

    # COMPANY RESPONSE INSIGHTS

    st.markdown("#### 🏢 Company Response Insights")

    if transitions.empty:

        st.info(
            "Company response insights will appear after status updates."
        )

    else:

        outcome_statuses = [
            "Interview",
            "Offer Received",
            "Rejected",
            "Assessment"
        ]

        outcome_events = transitions[
            transitions["new_status"].isin(outcome_statuses)
        ]

        if outcome_events.empty:

            st.info(
                "No interview, assessment, offer or rejection outcomes recorded yet."
            )

        else:

            company_outcomes = (
                outcome_events.groupby(
                    ["company_name", "new_status"]
                )["application_id"]
                .nunique()
                .unstack(fill_value=0)
                .reset_index()
            )

            company_outcomes.columns.name = None

            st.dataframe(
                company_outcomes,
                use_container_width=True,
                hide_index=True
            )

    st.divider()

    # RECENT APPLICATION ACTIVITY

    st.markdown("#### 🕒 Recent Application Activity")

    recent_activity = history_df.sort_values(
        "changed_at",
        ascending=False
    ).head(20).copy()

    recent_activity["Previous Status"] = (
        recent_activity["old_status"].fillna("New Application")
    )

    recent_activity["Date & Time"] = (
        recent_activity["changed_at"].dt.strftime(
            "%d %b %Y, %I:%M %p"
        )
    )

    st.dataframe(
        recent_activity[
            [
                "company_name",
                "job_title",
                "Previous Status",
                "new_status",
                "Date & Time"
            ]
        ].rename(columns={
            "company_name": "Company",
            "job_title": "Job Title",
            "new_status": "New Status"
        }),
        use_container_width=True,
        hide_index=True
    )

    st.caption(
        "This analysis uses recorded status history. It cannot reconstruct "
        "status changes that happened before history tracking was available."
    )


# --------------------------------------------------
# MAIN APPLICATION PAGE
# --------------------------------------------------

def render_applications(user_id):

    st.title("💼 Job Applications")

    st.caption(
        "Manage and track all your job applications in one place."
    )

    applications = get_applications(user_id)

    # SUMMARY METRICS

    total = len(applications)

    interviews = sum(
        app["status"] == "Interview"
        for app in applications
    )

    offers = sum(
        app["status"] == "Offer Received"
        for app in applications
    )

    pending = sum(
        app["status"] in [
            "Applied",
            "Under Review",
            "Assessment"
        ]
        for app in applications
    )

    col1, col2, col3, col4 = st.columns(4)

    col1.metric("Total Applications", total)
    col2.metric("Pending", pending)
    col3.metric("Interviews", interviews)
    col4.metric("Offers", offers)

    st.divider()

    # ADD APPLICATION

    with st.expander(
        "➕ Add New Application",
        expanded=not applications
    ):

        with st.form("add_application_form"):

            company = st.text_input("Company Name *")
            role = st.text_input("Job Title *")

            col1, col2 = st.columns(2)

            with col1:

                location = st.text_input("Location")

                job_type = st.selectbox(
                    "Job Type",
                    JOB_TYPES
                )

            with col2:

                application_date = st.date_input(
                    "Application Date",
                    value=date.today(),
                    max_value=date.today()
                )

                status = st.selectbox(
                    "Status",
                    STATUSES
                )

            job_url = st.text_input("Job Posting URL")
            notes = st.text_area("Notes")

            submitted = st.form_submit_button(
                "Save Application",
                use_container_width=True
            )

            if submitted:

                try:

                    add_application(
                        user_id,
                        company,
                        role,
                        location,
                        job_type,
                        application_date,
                        status,
                        job_url,
                        notes
                    )

                    st.success("Application saved successfully!")
                    st.rerun()

                except ValueError as error:

                    st.error(str(error))

    st.divider()

    # APPLICATION LISTING

    st.subheader("Your Applications")

    filter_status = st.selectbox(
        "Filter by Status",
        ["All"] + STATUSES,
        key="application_status_filter"
    )

    if filter_status != "All":

        applications = [
            app for app in applications
            if app["status"] == filter_status
        ]

    if not applications:

        st.info(
            "No applications found. "
            "Add your first application above."
        )

    else:

        display_data = []

        for app in applications:

            display_data.append({
                "Company": app["company_name"],
                "Job Title": app["job_title"],
                "Location": app["location"] or "-",
                "Type": app["job_type"] or "-",
                "Applied On": app["application_date"],
                "Status": app["status"]
            })

        st.dataframe(
            pd.DataFrame(display_data),
            use_container_width=True,
            hide_index=True
        )

        st.divider()

        # EDIT APPLICATION

        st.subheader("✏️ Edit or Delete Application")

        app_options = {
            (
                f"{app['company_name']} — "
                f"{app['job_title']} (ID: {app['id']})"
            ): app
            for app in applications
        }

        selected_label = st.selectbox(
            "Select an application",
            list(app_options.keys()),
            key="selected_application"
        )

        selected = app_options[selected_label]

        with st.form("edit_application_form"):

            company = st.text_input(
                "Company Name",
                value=selected["company_name"]
            )

            role = st.text_input(
                "Job Title",
                value=selected["job_title"]
            )

            location = st.text_input(
                "Location",
                value=selected["location"] or ""
            )

            current_type = selected["job_type"]

            type_index = (
                JOB_TYPES.index(current_type)
                if current_type in JOB_TYPES
                else 0
            )

            job_type = st.selectbox(
                "Job Type",
                JOB_TYPES,
                index=type_index
            )

            try:

                current_date = date.fromisoformat(
                    selected["application_date"]
                )

            except (ValueError, TypeError):

                current_date = date.today()

            application_date = st.date_input(
                "Application Date",
                value=min(current_date, date.today()),
                max_value=date.today()
            )

            current_status = selected["status"]

            status_index = (
                STATUSES.index(current_status)
                if current_status in STATUSES
                else 0
            )

            status = st.selectbox(
                "Status",
                STATUSES,
                index=status_index
            )

            job_url = st.text_input(
                "Job URL",
                value=selected["job_url"] or ""
            )

            notes = st.text_area(
                "Notes",
                value=selected["notes"] or ""
            )

            save = st.form_submit_button(
                "Update Application",
                use_container_width=True
            )

            if save:

                try:

                    updated = update_application(
                        selected["id"],
                        user_id,
                        company,
                        role,
                        location,
                        job_type,
                        application_date,
                        status,
                        job_url,
                        notes
                    )

                    if updated:

                        if current_status != status:

                            st.success(
                                f"Status updated: "
                                f"{current_status} → {status}"
                            )

                        else:

                            st.success(
                                "Application updated successfully!"
                            )

                        st.rerun()

                    else:

                        st.error(
                            "Application could not be found. "
                            "Refresh the page and try again."
                        )

                except ValueError as error:

                    st.error(str(error))

        # DELETE APPLICATION

        if st.button(
            "🗑️ Delete Selected Application",
            type="secondary"
        ):

            st.session_state[
                "confirm_delete_application"
            ] = selected["id"]

        if (
            st.session_state.get(
                "confirm_delete_application"
            ) == selected["id"]
        ):

            st.warning(
                f"Are you sure you want to delete "
                f"{selected['company_name']} — "
                f"{selected['job_title']}?"
            )

            col1, col2 = st.columns(2)

            with col1:

                if st.button(
                    "Confirm Delete",
                    type="primary"
                ):

                    deleted = delete_application(
                        selected["id"],
                        user_id
                    )

                    st.session_state.pop(
                        "confirm_delete_application",
                        None
                    )

                    if deleted:
                        st.success("Application deleted.")
                    else:
                        st.error("Application was not found.")

                    st.rerun()

            with col2:

                if st.button("Cancel Delete"):

                    st.session_state.pop(
                        "confirm_delete_application",
                        None
                    )

                    st.rerun()

        # SELECTED APPLICATION TIMELINE

        st.divider()

        with st.expander(
            "📅 View Selected Application Timeline",
            expanded=True
        ):

            render_application_timeline(
                user_id,
                selected["id"]
            )

    # COMPLETE STATUS HISTORY

    st.divider()

    with st.expander(
        "📜 View Complete Status History",
        expanded=False
    ):

        render_complete_status_history(user_id)

    # ADVANCED APPLICATION INTELLIGENCE

    st.divider()

    with st.expander(
        "🧠 Advanced Application Intelligence",
        expanded=False
    ):

        render_application_intelligence(user_id)
