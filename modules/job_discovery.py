
import json
import logging
import socket
import urllib.request
import urllib.error

from urllib.parse import urlparse

import streamlit as st

from database.db_manager import get_connection


# ==========================================================
# CONFIGURATION
# ==========================================================

API_URL = (
    "https://mcp.youth4work.com/"
    "api/v1/public/tools/search_jobs"
)

ALLOWED_JOB_DOMAIN = "youth4work.com"

API_TIMEOUT = 20
MAX_PAGE = 50

logger = logging.getLogger(__name__)


# ==========================================================
# HELPER FUNCTIONS
# ==========================================================

def clean_text(value):

    if value is None:
        return ""

    if isinstance(value, (dict, list)):
        return ""

    return str(value).strip()


def is_valid_job_url(url):

    url = clean_text(url)

    if not url:
        return False

    try:

        parsed = urlparse(url)

        hostname = (parsed.hostname or "").lower()

        return (
            parsed.scheme.lower() == "https"
            and (
                hostname == ALLOWED_JOB_DOMAIN
                or hostname.endswith("." + ALLOWED_JOB_DOMAIN)
            )
            and parsed.username is None
            and parsed.password is None
        )

    except (ValueError, TypeError):

        return False


def normalize_job_type(value):

    value = clean_text(value).lower()

    mapping = {
        "internship": "Internship",
        "full-time": "Full-time",
        "full time": "Full-time",
        "part-time": "Part-time",
        "part time": "Part-time",
        "work-from-home": "Remote",
        "remote": "Remote"
    }

    return mapping.get(value, "Not specified")


def format_salary(job):

    salary = clean_text(
        job.get("salaryLakhsPerYear")
    )

    if salary:
        return f"₹{salary} LPA"

    return "Not disclosed"


def format_skills(value):

    if isinstance(value, list):

        return ", ".join(
            clean_text(skill)
            for skill in value
            if clean_text(skill)
        )

    return clean_text(value)


def validate_api_response(data):

    if not isinstance(data, dict):
        return None, "Invalid response received from job provider."

    if "results" not in data:
        return None, "Job provider returned an unexpected response."

    results = data.get("results")

    if not isinstance(results, list):
        return None, "Job listings are currently unavailable."

    valid_results = [
        job for job in results
        if isinstance(job, dict)
    ]

    data["results"] = valid_results

    return data, None


# ==========================================================
# FETCH LIVE JOBS
# ==========================================================

def fetch_live_jobs(
    query,
    city,
    job_type,
    page=1
):

    query = clean_text(query)
    city = clean_text(city)

    try:

        page = int(page)

        if page < 1 or page > MAX_PAGE:

            return None, "Invalid result page selected."

    except (ValueError, TypeError, OverflowError):

        return None, "Please select a valid result page."

    payload = {
        "page": page
    }

    if query:
        payload["query"] = query

    if city:
        payload["city"] = city

    type_mapping = {
        "Internship": "internship",
        "Full-time": "full-time",
        "Part-time": "part-time",
        "Remote": "work-from-home"
    }

    if job_type in type_mapping:
        payload["type"] = type_mapping[job_type]

    try:

        request_data = json.dumps(
            payload
        ).encode("utf-8")

        request = urllib.request.Request(
            API_URL,
            data=request_data,
            headers={
                "Content-Type": "application/json",
                "Accept": "application/json",
                "User-Agent": "ApplyWise-JobDiscovery/2.0"
            },
            method="POST"
        )

        with urllib.request.urlopen(
            request,
            timeout=API_TIMEOUT
        ) as response:

            response_data = response.read().decode("utf-8")

            data = json.loads(response_data)

        validated_data, error = validate_api_response(data)

        if error:
            return None, error

        return validated_data, None

    except urllib.error.HTTPError as error:

        if error.code == 429:

            return None, (
                "Job provider rate limit reached. "
                "Please wait before searching again."
            )

        if error.code in [401, 403]:

            return None, (
                "The job provider temporarily denied this request. "
                "Please try again later."
            )

        if error.code == 404:

            return None, (
                "The job search service is currently unavailable."
            )

        if error.code >= 500:

            return None, (
                "The job provider server is temporarily unavailable. "
                "Please try again later."
            )

        logger.warning(
            "Job provider returned HTTP status %s",
            error.code
        )

        return None, (
            "Unable to retrieve job listings. "
            "Please try again."
        )

    except urllib.error.URLError as error:

        logger.warning(
            "Job provider connection error: %s",
            error.reason
        )

        return None, (
            "Unable to connect to the job provider. "
            "Check your internet connection."
        )

    except (TimeoutError, socket.timeout):

        return None, (
            "Job search request timed out. "
            "Please try again."
        )

    except (json.JSONDecodeError, UnicodeDecodeError):

        return None, (
            "The job provider returned an invalid response."
        )

    except (ValueError, TypeError):

        return None, (
            "Unable to process the job search request."
        )

    except Exception:

        logger.exception(
            "Unexpected error during live job search."
        )

        return None, (
            "Something went wrong while searching jobs. "
            "Please try again later."
        )


# ==========================================================
# SAVE JOB TO APPLYWISE DATABASE
# ==========================================================

def save_external_job(user_id, job):

    if not isinstance(job, dict):

        return False, "Invalid job information received."

    company = clean_text(
        job.get("company")
    ) or "Not specified"

    title = clean_text(
        job.get("title")
    )

    location = clean_text(
        job.get("city")
    )

    job_url = clean_text(
        job.get("url")
    )

    if not title:

        return False, "Job title is missing."

    if not is_valid_job_url(job_url):

        return False, (
            "This listing does not contain a valid "
            "Youth4work job link."
        )

    job_type = normalize_job_type(
        job.get("type")
    )

    skills = format_skills(
        job.get("skills")
    )

    salary = format_salary(job)

    description = clean_text(
        job.get("summary")
        or job.get("description")
    )

    experience = clean_text(
        job.get("experienceYears")
    )

    posted = clean_text(
        job.get("posted")
    )

    external_id = clean_text(
        job.get("id")
    )

    notes = (
        f"Source: Youth4work | "
        f"External Job ID: {external_id or 'Not available'} | "
        f"Experience: {experience or 'Not specified'} | "
        f"Posted: {posted or 'Not specified'}"
    )

    try:

        with get_connection() as conn:

            duplicate = conn.execute(
                """
                SELECT id
                FROM opportunities
                WHERE user_id = ?
                AND LOWER(TRIM(job_url)) = LOWER(?)
                LIMIT 1
                """,
                (user_id, job_url)
            ).fetchone()

            if duplicate:

                return False, (
                    "This job is already saved in your "
                    "ApplyWise opportunities."
                )

            conn.execute(
                """
                INSERT INTO opportunities (
                    user_id,
                    company_name,
                    job_title,
                    location,
                    job_type,
                    salary,
                    required_skills,
                    job_description,
                    deadline,
                    job_url,
                    status,
                    notes
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    user_id,
                    company,
                    title,
                    location,
                    job_type,
                    salary,
                    skills,
                    description,
                    None,
                    job_url,
                    "Saved",
                    notes
                )
            )

            conn.commit()

        return True, "Job successfully saved to ApplyWise!"

    except Exception:

        logger.exception(
            "Database error while saving external job."
        )

        return False, (
            "Unable to save this job right now. "
            "Please try again."
        )


# ==========================================================
# LIVE JOB SEARCH UI
# ==========================================================

def render_live_job_discovery(user_id):

    st.subheader("🌐 Live Job Discovery")

    st.caption(
        "Search publicly available Indian job listings "
        "directly through Youth4work."
    )

    st.info(
        "Listings are fetched from Youth4work. "
        "You can save selected jobs to your ApplyWise account."
    )

    # ------------------------------------------------------
    # SEARCH FORM
    # ------------------------------------------------------

    with st.form("applywise_live_job_search_form"):

        st.markdown("#### Search Job Listings")

        col1, col2 = st.columns(2)

        with col1:

            query = st.text_input(
                "Job Role / Keyword",
                value="Data Analyst",
                max_chars=100,
                placeholder="Example: Python Developer"
            )

        with col2:

            city = st.text_input(
                "Preferred City",
                max_chars=100,
                placeholder="Example: Delhi, Gurgaon, Noida"
            )

        col3, col4 = st.columns(2)

        with col3:

            job_type = st.selectbox(
                "Job Type",
                [
                    "Any",
                    "Internship",
                    "Full-time",
                    "Part-time",
                    "Remote"
                ]
            )

        with col4:

            page = st.number_input(
                "Result Page",
                min_value=1,
                max_value=MAX_PAGE,
                value=1,
                step=1
            )

        search_button = st.form_submit_button(
            "🔍 Search Live Jobs",
            use_container_width=True
        )

    # ------------------------------------------------------
    # API REQUEST
    # ------------------------------------------------------

    state_key = f"applywise_live_jobs_{user_id}"

    if search_button:

        query = query.strip()
        city = city.strip()

        if not query and not city:

            st.error(
                "Enter a job keyword or city to search."
            )

            st.session_state.pop(state_key, None)

        else:

            st.session_state.pop(state_key, None)

            with st.spinner("Searching live job listings..."):

                data, error = fetch_live_jobs(
                    query,
                    city,
                    job_type,
                    page
                )

            if error:

                st.error(error)

            else:

                st.session_state[state_key] = {
                    "data": data,
                    "query": query,
                    "city": city,
                    "job_type": job_type,
                    "page": int(page)
                }

                st.success("Job search completed successfully.")

    # ------------------------------------------------------
    # DISPLAY SEARCH RESULTS
    # ------------------------------------------------------

    search_state = st.session_state.get(state_key)

    if not search_state:
        return

    data = search_state.get("data", {})

    if not isinstance(data, dict):

        st.error("Search results could not be displayed.")
        return

    jobs = data.get("results", [])

    if not isinstance(jobs, list):

        st.error("Invalid job listings received.")
        return

    st.divider()

    st.markdown("### Search Results")

    st.caption(
        f"Keyword: {search_state['query'] or 'Any'}"
        f" | City: {search_state['city'] or 'Any'}"
        f" | Page: {search_state['page']}"
    )

    if not jobs:

        st.info(
            "No listings found for these search filters. "
            "Try another keyword or city."
        )

        browse_url = data.get("browseAll")

        if is_valid_job_url(browse_url):

            st.link_button(
                "Browse All Youth4work Jobs",
                browse_url
            )

        return

    st.write(
        f"**{len(jobs)} job listing(s) found on this page.**"
    )

    # ------------------------------------------------------
    # JOB CARDS
    # ------------------------------------------------------

    for index, job in enumerate(jobs):

        if not isinstance(job, dict):
            continue

        title = clean_text(
            job.get("title")
        ) or "Untitled Job"

        company = clean_text(
            job.get("company")
        ) or "Company not specified"

        location = clean_text(
            job.get("city")
        ) or "Location not specified"

        experience = clean_text(
            job.get("experienceYears")
        ) or "Not specified"

        posted = clean_text(
            job.get("posted")
        ) or "Not specified"

        salary = format_salary(job)

        skills = format_skills(
            job.get("skills")
        )

        job_url = clean_text(
            job.get("url")
        )

        external_id = clean_text(
            job.get("id")
        ) or str(index)

        with st.container(border=True):

            st.markdown(f"### {title}")

            st.write(f"**Company:** {company}")

            col1, col2 = st.columns(2)

            with col1:

                st.write(f"📍 **Location:** {location}")

                st.write(
                    f"💼 **Job Type:** "
                    f"{normalize_job_type(job.get('type'))}"
                )

            with col2:

                st.write(
                    f"🎓 **Experience:** {experience}"
                )

                st.write(f"💰 **Salary:** {salary}")

            st.caption(f"Posted: {posted}")

            if skills:

                st.write("**Skills:**")
                st.write(skills)

            if is_valid_job_url(job_url):

                st.link_button(
                    "View Job & Apply on Youth4work",
                    job_url
                )

                if st.button(
                    "➕ Save to My Opportunities",
                    key=(
                        f"save_youth4work_{user_id}_"
                        f"{external_id}_{index}"
                    ),
                    use_container_width=True
                ):

                    success, message = save_external_job(
                        user_id,
                        job
                    )

                    if success:
                        st.success(message)
                    else:
                        st.warning(message)

            else:

                st.warning(
                    "A valid original job link is not available."
                )

    # ------------------------------------------------------
    # PAGINATION INFORMATION
    # ------------------------------------------------------

    if data.get("hasMore"):

        st.caption(
            "More listings are available. Select the next "
            "result page in the search form to continue."
        )

    else:

        st.caption(
            "You have reached the last available page "
            "for this search."
        )

    browse_url = data.get("browseAll")

    if is_valid_job_url(browse_url):

        st.link_button(
            "Explore More Jobs on Youth4work",
            browse_url
        )
