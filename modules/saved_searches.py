
import streamlit as st

from datetime import datetime

from database.db_manager import (
    initialize_saved_searches_table,
    add_saved_search,
    get_saved_searches,
    update_saved_search,
    delete_saved_search,
    update_saved_search_schedule,
    get_scheduler_stats
)


JOB_TYPES = [
    "Any",
    "Internship",
    "Full-time",
    "Part-time",
    "Remote"
]

ALERT_FREQUENCIES = [
    "Daily",
    "Weekly"
]


def format_timestamp(value):

    if not value:
        return "Not available"

    try:
        parsed = datetime.fromisoformat(str(value))
        return parsed.strftime("%d %b %Y, %I:%M %p")

    except (ValueError, TypeError):
        return str(value)


def get_frequency_index(value):

    value = str(value or "Daily").title()

    return (
        ALERT_FREQUENCIES.index(value)
        if value in ALERT_FREQUENCIES
        else 0
    )


def get_job_type_index(value):

    value = str(value or "Any")

    return (
        JOB_TYPES.index(value)
        if value in JOB_TYPES
        else 0
    )


def render_saved_searches(user_id):

    initialize_saved_searches_table()

    st.subheader("🔖 Saved Job Searches")

    st.caption(
        "Manage your preferred job searches and "
        "configure automated job alert schedules."
    )

    searches = get_saved_searches(user_id)
    stats = get_scheduler_stats(user_id)

    # ==================================================
    # OVERVIEW
    # ==================================================

    total_searches = stats["total_searches"]
    active_searches = stats["active_searches"]
    paused_searches = stats["paused_searches"]

    daily_searches = sum(
        str(item["frequency"] or "Daily") == "Daily"
        for item in searches
    )

    weekly_searches = sum(
        str(item["frequency"] or "Daily") == "Weekly"
        for item in searches
    )

    col1, col2, col3, col4 = st.columns(4)

    col1.metric("Total Searches", total_searches)
    col2.metric("Active", active_searches)
    col3.metric("Paused", paused_searches)
    col4.metric("Weekly Searches", weekly_searches)

    col1, col2 = st.columns(2)

    col1.metric("Daily Searches", daily_searches)

    col2.metric(
        "Successful Runs",
        stats["successful_runs"]
    )

    st.divider()

    # ==================================================
    # CREATE NEW SEARCH
    # ==================================================

    with st.expander(
        "➕ Create New Saved Search",
        expanded=False
    ):

        with st.form("create_saved_search_form"):

            search_name = st.text_input(
                "Search Name",
                placeholder="Example: Data Analyst Internship"
            )

            keyword = st.text_input(
                "Job Role / Keyword",
                placeholder="Example: Data Analyst"
            )

            city = st.text_input(
                "Preferred City",
                placeholder="Example: Faridabad, Delhi, Gurgaon"
            )

            col1, col2 = st.columns(2)

            with col1:

                job_type = st.selectbox(
                    "Job Type",
                    JOB_TYPES
                )

            with col2:

                frequency = st.selectbox(
                    "Alert Frequency",
                    ALERT_FREQUENCIES
                )

            st.caption(
                "The first scheduled check will be due immediately "
                "after creating this search."
            )

            submitted = st.form_submit_button(
                "Save Search",
                use_container_width=True
            )

            if submitted:

                if not search_name.strip():

                    st.error("Please enter a search name.")

                elif not keyword.strip() and not city.strip():

                    st.error(
                        "Enter at least a job keyword or city."
                    )

                else:

                    try:

                        search_id = add_saved_search(
                            user_id=user_id,
                            search_name=search_name,
                            keyword=keyword,
                            city=city,
                            job_type=job_type
                        )

                        schedule_updated = update_saved_search_schedule(
                            user_id=user_id,
                            search_id=search_id,
                            frequency=frequency,
                            scheduler_status="Active"
                        )

                        if schedule_updated:

                            st.success(
                                "Saved search created successfully!"
                            )

                            st.rerun()

                        else:

                            st.warning(
                                "Search created, but schedule settings "
                                "could not be saved."
                            )

                    except Exception as error:

                        st.error(
                            "Unable to create saved search."
                        )

                        st.exception(error)

    st.divider()

    # ==================================================
    # SAVED SEARCH LIST
    # ==================================================

    st.markdown("### Your Saved Searches")

    if not searches:

        st.info(
            "You have not saved any searches yet. "
            "Create your first search above."
        )

        return

    for item in searches:

        search_id = item["id"]

        is_active = (
            item["scheduler_status"] == "Active"
            and int(item["is_active"]) == 1
        )

        frequency = item["frequency"] or "Daily"

        with st.container(border=True):

            col1, col2 = st.columns([4, 1])

            with col1:

                st.markdown(
                    f"### 🔎 {item['search_name']}"
                )

            with col2:

                if is_active:
                    st.success("Active")
                else:
                    st.warning("Paused")

            st.write(
                f"**Keyword:** {item['keyword'] or 'Any'}"
            )

            st.write(
                f"**City:** {item['city'] or 'Any'}"
            )

            st.write(
                f"**Job Type:** {item['job_type'] or 'Any'}"
            )

            st.write(
                f"**Alert Frequency:** {frequency}"
            )

            st.divider()

            # ==================================================
            # SCHEDULING INFORMATION
            # ==================================================

            st.markdown("**⏰ Scheduling Information**")

            col1, col2 = st.columns(2)

            with col1:

                st.caption("Last Checked")

                st.write(
                    format_timestamp(
                        item["last_checked_at"]
                    )
                )

            with col2:

                st.caption("Next Scheduled Check")

                if is_active:

                    st.write(
                        format_timestamp(
                            item["next_check_at"]
                        )
                    )

                else:

                    st.write("Paused")

            run_status = item["last_run_status"]

            if run_status == "Success":

                st.success("Last execution: Successful")

            elif run_status == "Failed":

                st.error("Last execution: Failed")

                if item["last_run_error"]:

                    with st.expander("View execution error"):

                        st.write(item["last_run_error"])

            else:

                st.info("No execution history available yet.")

            st.caption(
                f"Created: {format_timestamp(item['created_at'])}"
            )

            # ==================================================
            # EDIT SEARCH
            # ==================================================

            with st.expander("✏️ Edit Search"):

                with st.form(
                    f"edit_saved_search_{search_id}"
                ):

                    new_name = st.text_input(
                        "Search Name",
                        value=item["search_name"]
                    )

                    new_keyword = st.text_input(
                        "Job Role / Keyword",
                        value=item["keyword"] or ""
                    )

                    new_city = st.text_input(
                        "Preferred City",
                        value=item["city"] or ""
                    )

                    new_job_type = st.selectbox(
                        "Job Type",
                        JOB_TYPES,
                        index=get_job_type_index(
                            item["job_type"]
                        )
                    )

                    new_frequency = st.selectbox(
                        "Alert Frequency",
                        ALERT_FREQUENCIES,
                        index=get_frequency_index(frequency)
                    )

                    new_active = st.checkbox(
                        "Activate this saved search",
                        value=is_active
                    )

                    update_button = st.form_submit_button(
                        "Update Saved Search",
                        use_container_width=True
                    )

                    if update_button:

                        if not new_name.strip():

                            st.error(
                                "Search name cannot be empty."
                            )

                        elif (
                            not new_keyword.strip()
                            and not new_city.strip()
                        ):

                            st.error(
                                "Enter a keyword or city."
                            )

                        else:

                            try:

                                updated = update_saved_search(
                                    user_id=user_id,
                                    search_id=search_id,
                                    search_name=new_name,
                                    keyword=new_keyword,
                                    city=new_city,
                                    job_type=new_job_type,
                                    is_active=new_active
                                )

                                if updated:

                                    scheduler_status = (
                                        "Active"
                                        if new_active
                                        else "Paused"
                                    )

                                    schedule_updated = (
                                        update_saved_search_schedule(
                                            user_id=user_id,
                                            search_id=search_id,
                                            frequency=new_frequency,
                                            scheduler_status=scheduler_status
                                        )
                                    )

                                    if schedule_updated:

                                        st.success(
                                            "Saved search and "
                                            "scheduler settings updated!"
                                        )

                                        st.rerun()

                                    else:

                                        st.warning(
                                            "Search updated, but scheduler "
                                            "settings could not be updated."
                                        )

                                else:

                                    st.error(
                                        "Unable to update saved search."
                                    )

                            except Exception as error:

                                st.error(
                                    "An error occurred while updating "
                                    "the saved search."
                                )

                                st.exception(error)

            # ==================================================
            # QUICK PAUSE / RESUME
            # ==================================================

            action_label = (
                "⏸️ Pause Scheduler"
                if is_active
                else "▶️ Resume Scheduler"
            )

            if st.button(
                action_label,
                key=f"scheduler_toggle_{search_id}",
                use_container_width=True
            ):

                try:

                    new_status = (
                        "Paused"
                        if is_active
                        else "Active"
                    )

                    updated = update_saved_search_schedule(
                        user_id=user_id,
                        search_id=search_id,
                        frequency=frequency,
                        scheduler_status=new_status
                    )

                    if updated:

                        st.success(
                            f"Scheduler {new_status.lower()} successfully."
                        )

                        st.rerun()

                    else:

                        st.error(
                            "Unable to update scheduler status."
                        )

                except Exception as error:

                    st.error(
                        "Unable to change scheduler status."
                    )

                    st.exception(error)

            # ==================================================
            # DELETE SEARCH
            # ==================================================

            if st.button(
                "🗑️ Delete Search",
                key=f"delete_saved_search_{search_id}"
            ):

                try:

                    deleted = delete_saved_search(
                        user_id,
                        search_id
                    )

                    if deleted:

                        st.success(
                            "Saved search deleted successfully."
                        )

                        st.rerun()

                    else:

                        st.error(
                            "Unable to delete saved search."
                        )

                except Exception as error:

                    st.error(
                        "An error occurred while deleting "
                        "the saved search."
                    )

                    st.exception(error)
