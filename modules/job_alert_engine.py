
import logging

import pandas as pd
import streamlit as st

from modules.job_discovery import (
    fetch_live_jobs,
    is_valid_job_url,
)

from modules.job_matcher import (
    calculate_job_match,
    get_match_category,
)

from modules.profile import get_user_profile

from database.db_manager import (
    get_saved_searches,
    get_due_saved_searches,
    mark_saved_search_checked,
    is_job_alert_already_sent,
    save_job_alert_history,
    get_job_alert_history,
    get_pending_job_alert_notifications,
    mark_job_alert_notification_sent,
    mark_job_alert_notification_failed,
    get_job_alert_notification_stats,
)

from modules.notifications import create_notification


logger = logging.getLogger(__name__)

MAX_NOTIFICATION_ATTEMPTS = 5


# ==========================================================
# HELPER FUNCTIONS
# ==========================================================

def get_value(record, key, default=None):

    try:
        value = record[key]
        return default if value is None else value

    except (KeyError, IndexError, TypeError):
        return default


def is_search_active(search):

    value = get_value(search, "is_active", 0)

    return str(value).strip().lower() in (
        "1",
        "true",
        "yes",
    )


def normalize_job_response(response):

    if isinstance(response, tuple):

        if len(response) != 2:
            return [], "Unexpected API response format."

        jobs, error = response

        if error:
            return [], str(error)

    else:
        jobs = response

    if jobs is None:
        return [], None

    if not isinstance(jobs, list):
        return [], "Invalid job data received from API."

    return jobs, None


def get_job_details(job):

    return {
        "title": str(
            job.get("job_title") or "New Job Opportunity"
        ).strip(),

        "company": str(
            job.get("company_name") or "Company not specified"
        ).strip(),

        "location": str(
            job.get("location") or "Location not specified"
        ).strip(),

        "job_type": str(
            job.get("job_type") or "Not specified"
        ).strip(),

        "url": str(
            job.get("job_url") or ""
        ).strip(),
    }


def records_to_dataframe(records):

    if not records:
        return pd.DataFrame()

    try:
        return pd.DataFrame(
            [dict(record) for record in records]
        )

    except (TypeError, ValueError):
        return pd.DataFrame()


# ==========================================================
# JOB ALERT PRIORITY ENGINE V1
# ==========================================================

def calculate_alert_priority(profile, job):

    try:

        if not isinstance(job, dict):
            job = dict(job)

        match = calculate_job_match(
            profile=profile,
            opportunity=job,
            preferred_location="",
            preferred_job_type="Any",
        )

        score = match.get("score")

        if score is None:

            return {
                "priority": "Unclassified",
                "score": None,
                "confidence": "Insufficient",
                "reason": (
                    "Not enough recognizable job skill "
                    "information to calculate priority."
                ),
                "match": match,
            }

        if score >= 75:
            priority = "High"

        elif score >= 50:
            priority = "Medium"

        else:
            priority = "Low"

        reasons = match.get("match_reasons", [])

        return {
            "priority": priority,
            "score": score,
            "confidence": match["confidence"]["level"],
            "reason": " ".join(reasons),
            "match": match,
        }

    except Exception:

        logger.exception(
            "Unable to calculate job alert priority."
        )

        return {
            "priority": "Unclassified",
            "score": None,
            "confidence": "Insufficient",
            "reason": "Priority calculation unavailable.",
            "match": None,
        }


def get_priority_sort_order(priority):

    order = {
        "High": 4,
        "Medium": 3,
        "Low": 2,
        "Unclassified": 1,
    }

    return order.get(priority, 0)


# ==========================================================
# NOTIFICATION RETRY ENGINE
# ==========================================================

def process_pending_notifications(user_id):

    stats = {
        "sent": 0,
        "failed": 0,
        "retried": 0,
        "pending": 0,
        "errors": [],
    }

    try:

        pending_alerts = get_pending_job_alert_notifications(
            user_id,
            limit=100,
            max_attempts=MAX_NOTIFICATION_ATTEMPTS,
        ) or []

    except Exception:

        logger.exception(
            "Unable to retrieve pending notifications."
        )

        stats["errors"].append(
            "Pending notifications could not be retrieved."
        )

        return stats

    stats["pending"] = len(pending_alerts)

    for alert in pending_alerts:

        alert_id = get_value(alert, "id")

        if not alert_id:
            continue

        title = str(
            get_value(alert, "job_title")
            or "New Job Opportunity"
        ).strip()

        company = str(
            get_value(alert, "company_name")
            or "Company not specified"
        ).strip()

        location = str(
            get_value(alert, "location")
            or "Location not specified"
        ).strip()

        job_url = str(
            get_value(alert, "job_url", "") or ""
        ).strip()

        previous_status = str(
            get_value(
                alert,
                "notification_status",
                "pending",
            )
        ).lower()

        message = (
            "New matching opportunity found!\n\n"
            f"Role: {title}\n"
            f"Company: {company}\n"
            f"Location: {location}\n\n"
            f"Apply here: {job_url}"
        )

        try:

            if not job_url or not is_valid_job_url(job_url):
                raise ValueError(
                    "Invalid job application URL."
                )

            notification_id = create_notification(
                user_id=user_id,
                title=f"New Job: {title}",
                message=message,
                notification_type="job_alert",
                reference_id=alert_id,
            )

            if not notification_id:
                raise RuntimeError(
                    "Notification creation returned no ID."
                )

            updated = mark_job_alert_notification_sent(
                user_id,
                alert_id,
                notification_id,
            )

            if not updated:
                raise RuntimeError(
                    "Notification status could not be updated."
                )

            stats["sent"] += 1

            if previous_status == "failed":
                stats["retried"] += 1

        except Exception as error:

            logger.exception(
                "Notification delivery failed for alert ID %s.",
                alert_id,
            )

            stats["failed"] += 1

            try:

                mark_job_alert_notification_failed(
                    user_id,
                    alert_id,
                    str(error),
                )

            except Exception:

                logger.exception(
                    "Unable to update failed notification status."
                )

            stats["errors"].append(
                f"{title}: Notification delivery failed."
            )

    return stats


# ==========================================================
# SINGLE SAVED SEARCH EXECUTION
# ==========================================================

def execute_saved_search(user_id, search):

    result = {
        "checked": 0,
        "new_jobs": 0,
        "success": False,
        "errors": [],
    }

    search_id = get_value(search, "id")

    if not search_id:

        result["errors"].append(
            "Invalid saved search record."
        )

        return result

    keyword = str(
        get_value(search, "keyword", "") or ""
    ).strip()

    city = str(
        get_value(search, "city", "") or ""
    ).strip()

    job_type = str(
        get_value(search, "job_type", "Any") or "Any"
    ).strip()

    try:

        response = fetch_live_jobs(
            query=keyword,
            city=city,
            job_type=job_type,
            page=1,
        )

        jobs, fetch_error = normalize_job_response(response)

        if fetch_error:

            result["errors"].append(
                f"{keyword or 'Saved search'}: "
                "Could not retrieve job results."
            )

            return result

    except Exception:

        logger.exception(
            "Job search failed for search ID %s.",
            search_id,
        )

        result["errors"].append(
            f"{keyword or 'Saved search'}: Search failed."
        )

        return result

    for job in jobs:

        if not isinstance(job, dict):
            continue

        result["checked"] += 1

        details = get_job_details(job)

        job_url = details["url"]

        try:

            if not job_url or not is_valid_job_url(job_url):
                continue

        except Exception:

            logger.exception(
                "Job URL validation failed."
            )

            continue

        try:

            if is_job_alert_already_sent(
                user_id,
                job_url,
            ):
                continue

        except Exception:

            logger.exception(
                "Duplicate check failed."
            )

            result["errors"].append(
                f"{details['title']}: Duplicate check failed."
            )

            return result

        try:

            saved = save_job_alert_history(
                user_id=user_id,
                saved_search_id=search_id,
                job=job,
            )

            if saved:
                result["new_jobs"] += 1

        except Exception:

            logger.exception(
                "Unable to save job alert history."
            )

            result["errors"].append(
                f"{details['title']}: Could not save alert."
            )

            return result

    result["success"] = True

    return result


# ==========================================================
# SEARCH EXECUTION TRACKING
# ==========================================================

def record_search_execution(user_id, search_id, search_result):

    try:

        if search_result["success"]:

            marked = mark_saved_search_checked(
                user_id,
                search_id,
                run_status="Success",
                error_message=None,
            )

            if not marked:

                return False, (
                    "Search completed, but schedule tracking failed."
                )

            return True, None

        error_message = "; ".join(
            search_result["errors"]
        ) or "Job search execution failed."

        marked = mark_saved_search_checked(
            user_id,
            search_id,
            run_status="Failed",
            error_message=error_message,
        )

        if not marked:

            return False, (
                "Failed search execution could not be recorded."
            )

        return True, error_message

    except Exception:

        logger.exception(
            "Unable to record execution for search ID %s.",
            search_id,
        )

        return False, "Search execution tracking failed."


# ==========================================================
# MAIN JOB ALERT CHECK
# ==========================================================

def run_job_alert_check(user_id, force=False):

    result = {
        "status": "completed",
        "new_jobs": 0,
        "checked": 0,
        "searches_processed": 0,
        "searches_skipped": 0,
        "notifications_sent": 0,
        "notifications_failed": 0,
        "notifications_retried": 0,
        "errors": [],
    }

    try:

        if force:

            saved_searches = get_saved_searches(user_id) or []

            searches_to_process = [
                search
                for search in saved_searches
                if is_search_active(search)
            ]

        else:

            searches_to_process = (
                get_due_saved_searches(user_id) or []
            )

    except Exception:

        logger.exception(
            "Unable to retrieve scheduled saved searches."
        )

        result["status"] = "error"

        result["errors"].append(
            "Unable to retrieve saved searches."
        )

        return result

    for search in searches_to_process:

        search_id = get_value(search, "id")

        if not search_id:

            result["searches_skipped"] += 1

            result["errors"].append(
                "Invalid saved search record."
            )

            continue

        search_result = execute_saved_search(
            user_id,
            search,
        )

        result["checked"] += search_result["checked"]
        result["new_jobs"] += search_result["new_jobs"]

        result["errors"].extend(
            search_result["errors"]
        )

        tracked, tracking_error = record_search_execution(
            user_id,
            search_id,
            search_result,
        )

        if search_result["success"] and tracked:

            result["searches_processed"] += 1

        else:

            result["searches_skipped"] += 1

        if tracking_error and tracking_error not in result["errors"]:

            result["errors"].append(tracking_error)

    notification_stats = process_pending_notifications(
        user_id
    )

    result["notifications_sent"] = (
        notification_stats["sent"]
    )

    result["notifications_failed"] = (
        notification_stats["failed"]
    )

    result["notifications_retried"] = (
        notification_stats["retried"]
    )

    result["errors"].extend(
        notification_stats["errors"]
    )

    if (
        not searches_to_process
        and notification_stats["pending"] == 0
    ):

        result["status"] = "empty"

    return result


# ==========================================================
# JOB ALERT ANALYTICS & MONITORING V2
# ==========================================================

def render_job_alert_analytics(user_id):

    st.divider()

    st.subheader(
        "Job Alert Analytics & Monitoring"
    )

    st.caption(
        "Monitor notification delivery, discovery trends, "
        "saved search performance and failed notifications."
    )

    try:

        history = get_job_alert_history(user_id) or []

        notification_stats = (
            get_job_alert_notification_stats(user_id) or {}
        )

        saved_searches = get_saved_searches(user_id) or []

    except Exception:

        logger.exception(
            "Unable to load job alert analytics."
        )

        st.error(
            "Job alert analytics could not be loaded."
        )

        return

    history_df = records_to_dataframe(history)

    if isinstance(notification_stats, dict):
        stats = notification_stats

    else:

        try:
            stats = dict(notification_stats)

        except (TypeError, ValueError):
            stats = {}

    total = int(stats.get("total") or 0)
    sent = int(stats.get("sent") or 0)
    pending = int(stats.get("pending") or 0)
    failed = int(stats.get("failed") or 0)

    st.markdown("### Notification Delivery Overview")

    col1, col2, col3, col4 = st.columns(4)

    col1.metric("Total Alerts", total)
    col2.metric("Sent", sent)
    col3.metric("Pending", pending)
    col4.metric("Failed", failed)

    delivery_rate = (
        sent / total * 100
        if total > 0 else 0
    )

    st.markdown("**Notification Delivery Success Rate**")

    st.progress(
        min(max(delivery_rate / 100, 0.0), 1.0)
    )

    st.caption(
        f"{delivery_rate:.1f}% of recorded job alerts "
        "have successfully generated notifications."
    )

    st.divider()

    # DISCOVERY TRENDS

    st.markdown("### Job Discovery Trends")

    if (
        history_df.empty
        or "created_at" not in history_df.columns
    ):

        st.info(
            "Not enough discovery history available yet."
        )

    else:

        history_df["created_at"] = pd.to_datetime(
            history_df["created_at"],
            errors="coerce",
        )

        valid_dates = history_df.dropna(
            subset=["created_at"]
        ).copy()

        if valid_dates.empty:

            st.info(
                "Valid discovery dates are not available."
            )

        else:

            daily_df = (
                valid_dates
                .assign(
                    date=valid_dates["created_at"].dt.date
                )
                .groupby("date")
                .size()
                .reset_index(name="jobs_discovered")
                .sort_values("date")
            )

            st.markdown("**Daily Job Discovery**")

            st.line_chart(
                daily_df.set_index("date")[
                    "jobs_discovered"
                ]
            )

            monthly_df = (
                valid_dates
                .assign(
                    month=valid_dates["created_at"]
                    .dt.to_period("M")
                    .astype(str)
                )
                .groupby("month")
                .size()
                .reset_index(name="jobs_discovered")
                .sort_values("month")
            )

            st.markdown("**Monthly Job Discovery**")

            st.bar_chart(
                monthly_df.set_index("month")[
                    "jobs_discovered"
                ]
            )

    st.divider()

    # SAVED SEARCH PERFORMANCE

    st.markdown("### Saved Search Performance")

    if (
        history_df.empty
        or "saved_search_id" not in history_df.columns
    ):

        st.info(
            "No saved search performance data available."
        )

    else:

        search_names = {}

        for search in saved_searches:

            search_id = get_value(search, "id")

            search_name = (
                get_value(search, "search_name")
                or get_value(search, "keyword")
                or f"Search {search_id}"
            )

            if search_id is not None:

                search_names[str(search_id)] = str(
                    search_name
                )

        performance_df = history_df.copy()

        performance_df["search_name"] = (
            performance_df["saved_search_id"]
            .astype(str)
            .map(search_names)
            .fillna("Unknown Search")
        )

        performance = (
            performance_df
            .groupby("search_name")
            .size()
            .reset_index(name="jobs_discovered")
            .sort_values(
                "jobs_discovered",
                ascending=False,
            )
        )

        if performance.empty:

            st.info(
                "No saved search performance data available."
            )

        else:

            st.bar_chart(
                performance.set_index("search_name")[
                    "jobs_discovered"
                ]
            )

            st.dataframe(
                performance,
                use_container_width=True,
                hide_index=True,
            )

    st.divider()

    # FAILED NOTIFICATION MONITORING

    st.markdown("### Failed Notification Monitoring")

    if history_df.empty:

        st.info("No notification records available.")

    elif "notification_status" not in history_df.columns:

        st.info(
            "Notification status information is unavailable."
        )

    else:

        failed_df = history_df[
            history_df["notification_status"]
            .astype(str)
            .str.lower()
            .eq("failed")
        ].copy()

        if failed_df.empty:

            st.success(
                "No failed notifications found."
            )

        else:

            st.warning(
                f"{len(failed_df)} notification(s) "
                "require attention."
            )

            for _, alert in failed_df.iterrows():

                title = alert.get(
                    "job_title",
                    "Job Opportunity",
                )

                company = alert.get(
                    "company_name",
                    "Not specified",
                )

                attempts = alert.get(
                    "notification_attempts",
                    0,
                )

                error = alert.get(
                    "notification_error",
                    "No error details available.",
                )

                with st.expander(str(title)):

                    st.write(f"**Company:** {company}")
                    st.write(f"**Attempts:** {attempts}")
                    st.write(f"**Error:** {error}")

                    st.caption(
                        "Eligible failed notifications are "
                        "retried during the next alert check."
                    )

    st.divider()

    # RECENT ALERT RECORDS

    st.markdown("### Recent Job Alert Records")

    if history_df.empty:

        st.info("No job alert records available.")

    else:

        display_columns = [
            column
            for column in [
                "job_title",
                "company_name",
                "location",
                "job_type",
                "notification_status",
                "notification_attempts",
                "created_at",
            ]
            if column in history_df.columns
        ]

        if display_columns:

            st.dataframe(
                history_df[display_columns].head(20),
                use_container_width=True,
                hide_index=True,
            )


# ==========================================================
# SMART JOB ALERT PAGE
# ==========================================================

def render_job_alert_engine(user_id):

    st.subheader("Smart Job Alert Engine")

    st.caption(
        "Discover matching opportunities using saved searches "
        "and scheduled job checks."
    )

    # LOAD SAVED SEARCHES

    try:

        saved_searches = get_saved_searches(user_id) or []

    except Exception:

        logger.exception(
            "Unable to load saved searches."
        )

        st.error(
            "Saved searches could not be loaded."
        )

        return

    active_searches = [
        search
        for search in saved_searches
        if is_search_active(search)
    ]

    try:
        due_searches = get_due_saved_searches(user_id) or []

    except Exception:

        logger.exception(
            "Unable to retrieve due searches."
        )

        due_searches = []

    col1, col2, col3 = st.columns(3)

    col1.metric("Total Searches", len(saved_searches))
    col2.metric("Active Searches", len(active_searches))
    col3.metric("Due Searches", len(due_searches))

    st.divider()

    # SCHEDULE INFORMATION

    st.markdown("### Search Schedule Overview")

    if not saved_searches:

        st.info(
            "Create a saved search to start receiving job alerts."
        )

    else:

        schedule_rows = []

        for search in saved_searches:

            schedule_rows.append({

                "Search": get_value(
                    search,
                    "search_name",
                    "Unnamed Search",
                ),

                "Frequency": get_value(
                    search,
                    "frequency",
                    "Daily",
                ),

                "Status": get_value(
                    search,
                    "scheduler_status",
                    "Active",
                ),

                "Last Checked": get_value(
                    search,
                    "last_checked_at",
                    "Not checked",
                ),

                "Next Check": (
                    get_value(
                        search,
                        "next_check_at",
                        "Due immediately",
                    )
                    if is_search_active(search)
                    else "Paused"
                ),

                "Last Execution": get_value(
                    search,
                    "last_run_status",
                    "Not executed",
                ),

                "Last Error": get_value(
                    search,
                    "last_run_error",
                    "None",
                ),
            })

        st.dataframe(
            pd.DataFrame(schedule_rows),
            use_container_width=True,
            hide_index=True,
        )

    st.divider()

    # SCHEDULED CHECK

    st.markdown("### Scheduled Job Check")

    st.write(
        "Process searches whose scheduled check time has arrived."
    )

    if st.button(
        "Run Due Job Searches",
        use_container_width=True,
        key="run_due_job_alert_check",
    ):

        with st.spinner(
            "Processing due saved searches..."
        ):

            result = run_job_alert_check(
                user_id,
                force=False,
            )

        if result["status"] == "error":

            st.error(
                "Scheduled job check could not be completed."
            )

        elif result["status"] == "empty":

            st.info("No searches are currently due.")

        else:

            st.success("Scheduled check completed.")

            col1, col2, col3 = st.columns(3)

            col1.metric(
                "Searches Processed",
                result["searches_processed"],
            )

            col2.metric(
                "New Jobs",
                result["new_jobs"],
            )

            col3.metric(
                "Jobs Checked",
                result["checked"],
            )

            col1, col2 = st.columns(2)

            col1.metric(
                "Notifications Sent",
                result["notifications_sent"],
            )

            col2.metric(
                "Notifications Failed",
                result["notifications_failed"],
            )

            if result["errors"]:

                with st.expander("View Issues"):

                    for error in result["errors"]:
                        st.write(f"- {error}")

    st.divider()

    # MANUAL FORCE CHECK

    st.markdown("### Manual Job Search")

    st.caption(
        "This option checks all active saved searches immediately, "
        "even when their scheduled time has not arrived."
    )

    if st.button(
        "Check All Active Searches Now",
        use_container_width=True,
        key="force_job_alert_check",
    ):

        with st.spinner(
            "Checking all active saved searches..."
        ):

            result = run_job_alert_check(
                user_id,
                force=True,
            )

        if result["status"] == "error":

            st.error(
                "Manual job check could not be completed."
            )

        else:

            st.success("Manual job check completed.")

            col1, col2, col3 = st.columns(3)

            col1.metric("New Jobs", result["new_jobs"])
            col2.metric("Jobs Checked", result["checked"])

            col3.metric(
                "Searches Processed",
                result["searches_processed"],
            )

            col1, col2 = st.columns(2)

            col1.metric(
                "Notifications Sent",
                result["notifications_sent"],
            )

            col2.metric(
                "Notifications Failed",
                result["notifications_failed"],
            )

            if result["errors"]:

                with st.expander("View Issues"):

                    for error in result["errors"]:
                        st.write(f"- {error}")

    # ======================================================
    # SMART JOB ALERT PRIORITY
    # ======================================================

    st.divider()

    st.markdown("### Smart Job Alert Priority")

    try:

        history = get_job_alert_history(user_id) or []

    except Exception:

        logger.exception(
            "Unable to retrieve job alert history."
        )

        st.error(
            "Alert history could not be loaded."
        )

        history = []

    if not history:

        st.info(
            "No job alerts available for priority analysis yet."
        )

    else:

        try:

            profile = get_user_profile(user_id)

        except Exception:

            logger.exception(
                "Unable to load user profile."
            )

            profile = None

        if not profile:

            st.warning(
                "Your professional profile could not be loaded. "
                "Priority analysis is unavailable."
            )

        else:

            priority_results = []

            for job in history:

                try:
                    job_data = dict(job)

                except (TypeError, ValueError):
                    job_data = {}

                priority_data = calculate_alert_priority(
                    profile,
                    job_data,
                )

                priority_results.append({
                    "job": job_data,
                    "priority_data": priority_data,
                })

            # PRIORITY SORTING

            priority_results.sort(
                key=lambda item: (
                    get_priority_sort_order(
                        item["priority_data"]["priority"]
                    ),
                    item["priority_data"]["score"]
                    if item["priority_data"]["score"] is not None
                    else -1,
                ),
                reverse=True,
            )

            # SUMMARY

            high_count = sum(
                item["priority_data"]["priority"] == "High"
                for item in priority_results
            )

            medium_count = sum(
                item["priority_data"]["priority"] == "Medium"
                for item in priority_results
            )

            low_count = sum(
                item["priority_data"]["priority"] == "Low"
                for item in priority_results
            )

            unclassified_count = sum(
                item["priority_data"]["priority"] == "Unclassified"
                for item in priority_results
            )

            col1, col2, col3, col4 = st.columns(4)

            col1.metric("High Priority", high_count)
            col2.metric("Medium Priority", medium_count)
            col3.metric("Low Priority", low_count)
            col4.metric("Unclassified", unclassified_count)

            st.divider()

            # FILTER

            priority_filter = st.selectbox(
                "Filter by Priority",
                [
                    "All",
                    "High",
                    "Medium",
                    "Low",
                    "Unclassified",
                ],
                key="job_alert_priority_filter",
            )

            filtered_results = [
                item
                for item in priority_results
                if (
                    priority_filter == "All"
                    or item["priority_data"]["priority"]
                    == priority_filter
                )
            ]

            st.caption(
                f"Showing {len(filtered_results)} "
                f"of {len(priority_results)} job alerts."
            )

            # JOB CARDS

            for index, item in enumerate(filtered_results):

                job = item["job"]
                priority_data = item["priority_data"]

                job_title = get_value(
                    job,
                    "job_title",
                    "Job Opportunity",
                )

                company_name = get_value(
                    job,
                    "company_name",
                    "Not specified",
                )

                location = get_value(
                    job,
                    "location",
                    "Not specified",
                )

                job_type = get_value(
                    job,
                    "job_type",
                    "Not specified",
                )

                job_url = str(
                    get_value(job, "job_url", "") or ""
                ).strip()

                created_at = get_value(
                    job,
                    "created_at",
                    "Not available",
                )

                notification_status = str(
                    get_value(
                        job,
                        "notification_status",
                        "pending",
                    )
                ).capitalize()

                priority = priority_data["priority"]
                score = priority_data["score"]

                with st.container(border=True):

                    st.markdown(
                        f"**{job_title}**"
                    )

                    st.caption(
                        f"{company_name} • {location}"
                    )

                    st.caption(
                        f"Job Type: {job_type}"
                    )

                    col1, col2 = st.columns(2)

                    with col1:

                        st.metric(
                            "Priority",
                            priority,
                        )

                    with col2:

                        if score is not None:

                            st.metric(
                                "Profile Match",
                                f"{score:.1f}%",
                            )

                        else:

                            st.metric(
                                "Profile Match",
                                "N/A",
                            )

                    if score is not None:

                        st.progress(
                            max(
                                0.0,
                                min(1.0, score / 100)
                            )
                        )

                    st.write(
                        "**Why this priority?**"
                    )

                    st.caption(
                        priority_data["reason"]
                    )

                    st.caption(
                        f"Match confidence: "
                        f"{priority_data['confidence']}"
                    )

                    st.caption(
                        f"Discovered: {created_at}"
                    )

                    st.caption(
                        f"Notification: {notification_status}"
                    )

                    if job_url:

                        try:

                            if is_valid_job_url(job_url):

                                st.link_button(
                                    "View Job",
                                    job_url,
                                    key=f"priority_job_link_{index}",
                                )

                            else:

                                st.caption(
                                    "Job application link is unavailable."
                                )

                        except Exception:

                            st.caption(
                                "Job application link is unavailable."
                            )

                    else:

                        st.caption(
                            "Job application link is unavailable."
                        )

                    match_result = priority_data["match"]

                    if match_result:

                        with st.expander(
                            "View Detailed Priority Analysis"
                        ):

                            st.write(
                                f"**Priority:** {priority}"
                            )

                            st.write(
                                f"**Match Category:** "
                                f"{get_match_category(score)}"
                            )

                            st.write(
                                f"**Skill Match:** "
                                f"{match_result['skill_score']}"
                            )

                            st.write(
                                f"**Role Match:** "
                                f"{match_result['role_score']}"
                            )

                            st.write("**Matched Skills**")

                            st.write(
                                ", ".join(
                                    match_result["matched_skills"]
                                ) or "None"
                            )

                            st.write("**Missing Skills**")

                            st.write(
                                ", ".join(
                                    match_result["missing_skills"]
                                ) or "None"
                            )

                            st.caption(
                                f"Skill source: "
                                f"{match_result['skill_source']}"
                            )

            # EXPLANATION

            with st.expander(
                "How does Job Alert Priority work?"
            ):

                st.write(
                    "**High Priority (75–100):** "
                    "Strong profile compatibility."
                )

                st.write(
                    "**Medium Priority (50–74.99):** "
                    "Moderate profile compatibility."
                )

                st.write(
                    "**Low Priority (Below 50):** "
                    "Lower profile compatibility."
                )

                st.write(
                    "**Unclassified:** "
                    "Insufficient recognizable job skill information."
                )

                st.caption(
                    "Priority is calculated dynamically using "
                    "your professional profile and available "
                    "job information. It does not guarantee selection."
                )

    # ======================================================
    # ANALYTICS
    # ======================================================

    render_job_alert_analytics(user_id)
