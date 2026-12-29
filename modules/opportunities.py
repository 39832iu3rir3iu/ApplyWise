
import streamlit as st
import pandas as pd
import re

from datetime import date
from database.db_manager import get_connection
from modules.job_matcher import render_job_match_analysis
from modules.job_discovery import render_live_job_discovery
from modules.saved_searches import render_saved_searches
from modules.job_alert_engine import render_job_alert_engine


# ==========================================================
# CONSTANTS
# ==========================================================

OPPORTUNITY_STATUSES = [
    "Saved",
    "Interested",
    "Applied",
    "Closed"
]

JOB_TYPES = [
    "Internship",
    "Full-time",
    "Part-time",
    "Remote",
    "Contract"
]

COMMON_SKILLS = [
    "Python", "SQL", "MySQL", "PostgreSQL",
    "Excel", "Advanced Excel", "Power BI",
    "Tableau", "Looker", "Pandas", "NumPy",
    "Matplotlib", "Seaborn", "Machine Learning",
    "Deep Learning", "Statistics", "Data Analysis",
    "Data Visualization", "R", "Java", "C++",
    "AWS", "Azure", "Google Cloud", "Git",
    "GitHub", "Docker", "TensorFlow", "Scikit-learn",
    "NLP", "Artificial Intelligence", "ETL",
    "Data Engineering", "Big Data"
]


# ==========================================================
# HELPER FUNCTIONS
# ==========================================================

def clean_text(value):

    if value is None:
        return ""

    try:
        if pd.isna(value):
            return ""
    except (ValueError, TypeError):
        pass

    return str(value).strip()


def normalize_column_name(column):

    return re.sub(
        r"[^a-z0-9]",
        "",
        str(column).lower()
    )


def get_csv_value(row, aliases):

    normalized = {
        normalize_column_name(column): value
        for column, value in row.items()
    }

    for alias in aliases:

        key = normalize_column_name(alias)

        if key in normalized:
            return clean_text(normalized[key])

    return ""


def extract_skills(text):

    if not text:
        return []

    text_lower = text.lower()
    found = []

    for skill in COMMON_SKILLS:

        pattern = (
            r"(?<![a-z0-9])"
            + re.escape(skill.lower())
            + r"(?![a-z0-9])"
        )

        if re.search(pattern, text_lower):
            found.append(skill)

    return found


def parse_deadline(value):

    value = clean_text(value)

    if not value:
        return None

    try:

        parsed = pd.to_datetime(
            value,
            errors="coerce"
        )

        if pd.isna(parsed):
            return None

        return parsed.date()

    except (ValueError, TypeError):
        return None


# ==========================================================
# ADD OPPORTUNITY
# ==========================================================

def add_opportunity(user_id, data):

    with get_connection() as conn:

        cursor = conn.execute(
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
                data["company_name"],
                data["job_title"],
                data["location"],
                data["job_type"],
                data["salary"],
                data["required_skills"],
                data["job_description"],
                str(data["deadline"]) if data["deadline"] else None,
                data["job_url"],
                data["status"],
                data["notes"]
            )
        )

        conn.commit()

        return cursor.lastrowid


# ==========================================================
# GET OPPORTUNITIES
# ==========================================================

def get_opportunities(user_id):

    with get_connection() as conn:

        records = conn.execute(
            """
            SELECT *
            FROM opportunities
            WHERE user_id = ?
            ORDER BY created_at DESC, id DESC
            """,
            (user_id,)
        ).fetchall()

    return [dict(record) for record in records]


# ==========================================================
# UPDATE OPPORTUNITY
# ==========================================================

def update_opportunity(user_id, opportunity_id, data):

    with get_connection() as conn:

        conn.execute(
            """
            UPDATE opportunities
            SET company_name = ?,
                job_title = ?,
                location = ?,
                job_type = ?,
                salary = ?,
                required_skills = ?,
                job_description = ?,
                deadline = ?,
                job_url = ?,
                status = ?,
                notes = ?
            WHERE id = ? AND user_id = ?
            """,
            (
                data["company_name"],
                data["job_title"],
                data["location"],
                data["job_type"],
                data["salary"],
                data["required_skills"],
                data["job_description"],
                str(data["deadline"]) if data["deadline"] else None,
                data["job_url"],
                data["status"],
                data["notes"],
                opportunity_id,
                user_id
            )
        )

        conn.commit()


# ==========================================================
# DELETE OPPORTUNITY
# ==========================================================

def delete_opportunity(user_id, opportunity_id):

    with get_connection() as conn:

        conn.execute(
            """
            DELETE FROM opportunities
            WHERE id = ? AND user_id = ?
            """,
            (opportunity_id, user_id)
        )

        conn.commit()


# ==========================================================
# CSV JOB IMPORT
# ==========================================================

def import_jobs_from_csv(user_id, uploaded_file):

    try:
        df = pd.read_csv(uploaded_file)

    except Exception as error:
        return 0, 0, f"Unable to read CSV: {error}"

    if df.empty:
        return 0, 0, "The uploaded CSV file is empty."

    available_columns = [
        normalize_column_name(column)
        for column in df.columns
    ]

    company_aliases = [
        "company",
        "company_name",
        "employer",
        "organization"
    ]

    title_aliases = [
        "job_title",
        "title",
        "role",
        "position"
    ]

    has_company = any(
        normalize_column_name(alias) in available_columns
        for alias in company_aliases
    )

    has_title = any(
        normalize_column_name(alias) in available_columns
        for alias in title_aliases
    )

    if not has_company or not has_title:

        return (
            0,
            0,
            "CSV must contain Company and Job Title columns."
        )

    imported = 0
    skipped = 0

    for _, row in df.iterrows():

        company = get_csv_value(row, company_aliases)
        title = get_csv_value(row, title_aliases)

        if not company or not title:
            skipped += 1
            continue

        location = get_csv_value(
            row,
            ["location", "city", "job_location"]
        )

        job_type = get_csv_value(
            row,
            ["job_type", "employment_type", "type"]
        )

        salary = get_csv_value(
            row,
            ["salary", "stipend", "compensation"]
        )

        skills = get_csv_value(
            row,
            ["required_skills", "skills", "technologies"]
        )

        description = get_csv_value(
            row,
            ["job_description", "description", "details"]
        )

        deadline = parse_deadline(
            get_csv_value(
                row,
                ["deadline", "application_deadline", "last_date"]
            )
        )

        job_url = get_csv_value(
            row,
            ["job_url", "url", "apply_link", "link"]
        )

        # Normalize job type

        normalized_type = job_type.lower()

        if normalized_type in [
            "remote job",
            "work from home",
            "work-from-home"
        ]:
            job_type = "Remote"

        elif normalized_type in [
            "full time",
            "fulltime",
            "full-time"
        ]:
            job_type = "Full-time"

        elif normalized_type in [
            "part time",
            "parttime",
            "part-time"
        ]:
            job_type = "Part-time"

        elif normalized_type in [
            "intern",
            "internship"
        ]:
            job_type = "Internship"

        elif job_type not in JOB_TYPES:
            job_type = "Not specified"

        # Check duplicate

        with get_connection() as conn:

            if job_url:

                duplicate = conn.execute(
                    """
                    SELECT id
                    FROM opportunities
                    WHERE user_id = ?
                    AND job_url = ?
                    LIMIT 1
                    """,
                    (user_id, job_url)
                ).fetchone()

            else:

                duplicate = conn.execute(
                    """
                    SELECT id
                    FROM opportunities
                    WHERE user_id = ?
                    AND LOWER(company_name) = LOWER(?)
                    AND LOWER(job_title) = LOWER(?)
                    LIMIT 1
                    """,
                    (user_id, company, title)
                ).fetchone()

        if duplicate:
            skipped += 1
            continue

        data = {
            "company_name": company,
            "job_title": title,
            "location": location,
            "job_type": job_type,
            "salary": salary,
            "required_skills": skills,
            "job_description": description,
            "deadline": deadline,
            "job_url": job_url,
            "status": "Saved",
            "notes": "Imported from CSV"
        }

        try:

            add_opportunity(user_id, data)
            imported += 1

        except Exception:
            skipped += 1

    return imported, skipped, None


# ==========================================================
# JOB MARKET INTELLIGENCE
# ==========================================================

def render_market_intelligence(opportunities):

    st.subheader("📊 Job Market Intelligence")

    st.caption(
        "Insights calculated from job opportunities "
        "saved or imported into your ApplyWise account."
    )

    if not opportunities:

        st.info(
            "Add opportunities manually or import a CSV "
            "to generate market insights."
        )

        return

    df = pd.DataFrame(opportunities)

    # ROLE DEMAND

    st.markdown("#### Most Frequently Listed Job Roles")

    role_data = (
        df["job_title"]
        .fillna("Unknown")
        .value_counts()
        .head(10)
    )

    st.bar_chart(
        role_data,
        x_label="Job Role",
        y_label="Number of Listings"
    )

    # LOCATION DEMAND

    st.markdown("#### Location-wise Opportunities")

    location_data = (
        df["location"]
        .fillna("")
        .replace("", "Not specified")
        .value_counts()
        .head(10)
    )

    st.bar_chart(
        location_data,
        x_label="Location",
        y_label="Number of Listings"
    )

    # JOB TYPE DISTRIBUTION

    st.markdown("#### Employment Type Distribution")

    job_type_data = (
        df["job_type"]
        .fillna("Not specified")
        .value_counts()
    )

    st.bar_chart(
        job_type_data,
        x_label="Job Type",
        y_label="Number of Listings"
    )

    # TRENDING SKILLS

    st.markdown("#### Most Demanded Skills")

    skill_counts = {}

    for _, item in df.iterrows():

        text = (
            clean_text(item.get("required_skills"))
            + " "
            + clean_text(item.get("job_description"))
        )

        skills = extract_skills(text)

        for skill in skills:

            skill_counts[skill] = (
                skill_counts.get(skill, 0) + 1
            )

    if skill_counts:

        skill_df = pd.DataFrame(
            list(skill_counts.items()),
            columns=["Skill", "Listings"]
        )

        skill_df = skill_df.sort_values(
            "Listings",
            ascending=False
        ).head(15)

        st.bar_chart(
            skill_df.set_index("Skill"),
            x_label="Skill",
            y_label="Number of Listings"
        )

        st.caption(
            "Skill counts represent listings containing each skill, "
            "not the number of individual mentions."
        )

    else:

        st.info(
            "No recognizable skills found in available "
            "job descriptions or required-skills fields."
        )


# ==========================================================
# CSV IMPORT SECTION
# ==========================================================

def render_csv_import(user_id):

    st.subheader("📥 Import Job Listings")

    st.write(
        "Import multiple job opportunities using a CSV file."
    )

    st.caption(
        "Required columns: company_name and job_title. "
        "Optional columns: location, job_type, salary, "
        "required_skills, job_description, deadline and job_url."
    )

    template = pd.DataFrame([
        {
            "company_name": "Example Company",
            "job_title": "Data Analyst Intern",
            "location": "Gurugram",
            "job_type": "Internship",
            "salary": "15000/month",
            "required_skills": "Python, SQL, Excel, Power BI",
            "job_description": "Data analysis internship",
            "deadline": "2027-01-15",
            "job_url": "https://example.com/job"
        }
    ])

    st.download_button(
        "Download CSV Template",
        data=template.to_csv(index=False).encode("utf-8"),
        file_name="applywise_job_template.csv",
        mime="text/csv"
    )

    uploaded_file = st.file_uploader(
        "Upload Job Listings CSV",
        type=["csv"],
        key="job_csv_upload"
    )

    if uploaded_file is not None:

        try:

            preview_df = pd.read_csv(uploaded_file)

            st.write("CSV Preview")

            st.dataframe(
                preview_df.head(10),
                use_container_width=True,
                hide_index=True
            )

            uploaded_file.seek(0)

            if st.button(
                "Import Job Listings",
                use_container_width=True,
                key="import_job_csv_button"
            ):

                imported, skipped, error = import_jobs_from_csv(
                    user_id,
                    uploaded_file
                )

                if error:
                    st.error(error)

                else:

                    st.success(
                        f"Successfully imported {imported} jobs. "
                        f"Skipped {skipped} duplicate or invalid rows."
                    )

                    st.rerun()

        except Exception as error:

            st.error(
                f"Could not preview the CSV file: {error}"
            )


# ==========================================================
# ADD OPPORTUNITY FORM
# ==========================================================

def render_add_opportunity(user_id):

    with st.expander(
        "➕ Add New Opportunity",
        expanded=False
    ):

        with st.form("add_opportunity_form"):

            st.subheader("Job Information")

            col1, col2 = st.columns(2)

            with col1:

                company = st.text_input("Company Name")
                job_title = st.text_input("Job Title")
                location = st.text_input("Job Location")

            with col2:

                job_type = st.selectbox(
                    "Job Type",
                    JOB_TYPES
                )

                salary = st.text_input(
                    "Salary / Stipend",
                    placeholder="Example: ₹15,000/month"
                )

                deadline = st.date_input(
                    "Application Deadline",
                    value=None
                )

            st.subheader("Job Requirements")

            skills = st.text_area(
                "Required Skills",
                placeholder="Python, SQL, Excel, Power BI..."
            )

            description = st.text_area(
                "Job Description",
                height=120
            )

            job_url = st.text_input("Job Posting URL")
            notes = st.text_area("Personal Notes")

            status = st.selectbox(
                "Opportunity Status",
                OPPORTUNITY_STATUSES
            )

            submit = st.form_submit_button(
                "Save Opportunity",
                use_container_width=True
            )

            if submit:

                if not company.strip() or not job_title.strip():

                    st.error(
                        "Company Name and Job Title are required."
                    )

                else:

                    data = {
                        "company_name": company.strip(),
                        "job_title": job_title.strip(),
                        "location": location.strip(),
                        "job_type": job_type,
                        "salary": salary.strip(),
                        "required_skills": skills.strip(),
                        "job_description": description.strip(),
                        "deadline": deadline,
                        "job_url": job_url.strip(),
                        "status": status,
                        "notes": notes.strip()
                    }

                    add_opportunity(user_id, data)

                    st.success(
                        "Opportunity saved successfully!"
                    )

                    st.rerun()


# ==========================================================
# SUMMARY METRICS
# ==========================================================

def render_summary_metrics(opportunities):

    total = len(opportunities)

    saved = sum(
        item["status"] == "Saved"
        for item in opportunities
    )

    interested = sum(
        item["status"] == "Interested"
        for item in opportunities
    )

    applied = sum(
        item["status"] == "Applied"
        for item in opportunities
    )

    col1, col2, col3, col4 = st.columns(4)

    col1.metric("Total Opportunities", total)
    col2.metric("Saved", saved)
    col3.metric("Interested", interested)
    col4.metric("Applied", applied)


# ==========================================================
# SEARCH AND FILTER
# ==========================================================

def filter_opportunities(opportunities):

    st.subheader("Manage Opportunities")

    col1, col2 = st.columns(2)

    with col1:

        search = st.text_input(
            "Search",
            placeholder="Search company, job title, skills or location..."
        )

    with col2:

        selected_status = st.selectbox(
            "Filter by Status",
            ["All"] + OPPORTUNITY_STATUSES
        )

    col3, col4 = st.columns(2)

    with col3:

        selected_type = st.selectbox(
            "Filter by Job Type",
            ["All"] + JOB_TYPES
        )

    with col4:

        location_filter = st.text_input(
            "Filter by Location",
            placeholder="Example: Gurugram"
        )

    filtered = []

    for item in opportunities:

        searchable = " ".join([
            clean_text(item["company_name"]),
            clean_text(item["job_title"]),
            clean_text(item["location"]),
            clean_text(item["required_skills"]),
            clean_text(item["job_description"])
        ]).lower()

        if search.lower() not in searchable:
            continue

        if (
            selected_status != "All"
            and item["status"] != selected_status
        ):
            continue

        if (
            selected_type != "All"
            and item["job_type"] != selected_type
        ):
            continue

        if (
            location_filter.lower()
            not in clean_text(item["location"]).lower()
        ):
            continue

        filtered.append(item)

    st.caption(
        f"Showing {len(filtered)} of {len(opportunities)} opportunities."
    )

    return filtered


# ==========================================================
# EDIT OPPORTUNITY
# ==========================================================

def render_edit_opportunity(user_id, item):

    with st.expander("Edit Opportunity"):

        with st.form(f"edit_opportunity_{item['id']}"):

            company = st.text_input(
                "Company",
                value=item["company_name"] or ""
            )

            title = st.text_input(
                "Job Title",
                value=item["job_title"] or ""
            )

            location = st.text_input(
                "Location",
                value=item["location"] or ""
            )

            current_type = item["job_type"]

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

            salary = st.text_input(
                "Salary",
                value=item["salary"] or ""
            )

            skills = st.text_area(
                "Required Skills",
                value=item["required_skills"] or ""
            )

            description = st.text_area(
                "Job Description",
                value=item["job_description"] or ""
            )

            deadline_value = parse_deadline(
                item["deadline"]
            )

            deadline = st.date_input(
                "Deadline",
                value=deadline_value
            )

            job_url = st.text_input(
                "Job URL",
                value=item["job_url"] or ""
            )

            current_status = item["status"]

            status_index = (
                OPPORTUNITY_STATUSES.index(current_status)
                if current_status in OPPORTUNITY_STATUSES
                else 0
            )

            status = st.selectbox(
                "Status",
                OPPORTUNITY_STATUSES,
                index=status_index
            )

            notes = st.text_area(
                "Notes",
                value=item["notes"] or ""
            )

            save = st.form_submit_button(
                "Update Opportunity"
            )

            if save:

                if not company.strip() or not title.strip():

                    st.error(
                        "Company and Job Title are required."
                    )

                else:

                    data = {
                        "company_name": company.strip(),
                        "job_title": title.strip(),
                        "location": location.strip(),
                        "job_type": job_type,
                        "salary": salary.strip(),
                        "required_skills": skills.strip(),
                        "job_description": description.strip(),
                        "deadline": deadline,
                        "job_url": job_url.strip(),
                        "status": status,
                        "notes": notes.strip()
                    }

                    update_opportunity(
                        user_id,
                        item["id"],
                        data
                    )

                    st.success("Opportunity updated!")

                    st.rerun()


# ==========================================================
# DELETE OPPORTUNITY
# ==========================================================

def render_delete_opportunity(user_id, item):

    delete_key = f"delete_opportunity_{item['id']}"

    confirm_key = f"confirm_opportunity_delete_{item['id']}"

    if st.button(
        "🗑️ Delete Opportunity",
        key=delete_key
    ):

        st.session_state[confirm_key] = True

    if st.session_state.get(confirm_key):

        st.warning(
            "Are you sure you want to delete this opportunity?"
        )

        col1, col2 = st.columns(2)

        with col1:

            if st.button(
                "Confirm Delete",
                key=f"confirm_delete_{item['id']}"
            ):

                delete_opportunity(
                    user_id,
                    item["id"]
                )

                st.session_state.pop(confirm_key, None)

                st.success("Opportunity deleted.")

                st.rerun()

        with col2:

            if st.button(
                "Cancel",
                key=f"cancel_delete_{item['id']}"
            ):

                st.session_state.pop(confirm_key, None)

                st.rerun()


# ==========================================================
# OPPORTUNITY CARDS
# ==========================================================

def render_opportunity_cards(user_id, filtered):

    if not filtered:

        st.info("No matching opportunities found.")
        return

    for item in filtered:

        with st.container(border=True):

            col1, col2 = st.columns([4, 1])

            with col1:

                st.subheader(
                    f"{item['job_title']} at {item['company_name']}"
                )

                st.caption(
                    f"📍 {item['location'] or 'Location not specified'}"
                )

            with col2:

                st.markdown(
                    f"**{item['status']}**"
                )

            details_col1, details_col2 = st.columns(2)

            details_col1.write(
                f"**Job Type:** "
                f"{item['job_type'] or 'Not specified'}"
            )

            details_col2.write(
                f"**Salary:** "
                f"{item['salary'] or 'Not specified'}"
            )

            if item["deadline"]:

                st.write(
                    f"**Deadline:** {item['deadline']}"
                )

                try:

                    deadline_date = date.fromisoformat(
                        item["deadline"]
                    )

                    if deadline_date < date.today():

                        st.warning(
                            "Application deadline has passed."
                        )

                    elif deadline_date == date.today():

                        st.warning(
                            "Application deadline is today."
                        )

                except (ValueError, TypeError):
                    pass

            if item["required_skills"]:

                st.write("**Required Skills:**")
                st.write(item["required_skills"])

            if item["job_description"]:

                with st.expander("View Job Description"):
                    st.write(item["job_description"])

            if item["notes"]:

                with st.expander("Personal Notes"):
                    st.write(item["notes"])

            if item["job_url"]:

                st.link_button(
                    "Open Job Posting",
                    item["job_url"]
                )

            render_edit_opportunity(user_id, item)

            render_delete_opportunity(user_id, item)


# ==========================================================
# MAIN OPPORTUNITIES PAGE
# ==========================================================

def render_opportunities(user_id):

    st.title("🔎 Job Opportunities")

    st.caption(
        "Discover, save and organize career opportunities "
        "with job market intelligence."
    )

    opportunities = get_opportunities(user_id)

    # ======================================================
    # SMART JOB MATCHING
    # ======================================================

    with st.expander(
        "🎯 Smart Job Matching Engine",
        expanded=True
    ):

        render_job_match_analysis(
            user_id,
            opportunities
        )

    st.divider()

    # ======================================================
    # SUMMARY METRICS
    # ======================================================

    render_summary_metrics(opportunities)

    st.divider()

    # ======================================================
    # ADD NEW OPPORTUNITY
    # ======================================================

    render_add_opportunity(user_id)

    st.divider()

    # ======================================================
    # CSV IMPORT
    # ======================================================

    with st.expander(
        "📂 Import Opportunities from CSV",
        expanded=False
    ):

        render_csv_import(user_id)

    st.divider()

    # ======================================================
    # LIVE JOB DISCOVERY
    # ======================================================

    with st.expander(
        "🌐 Live Job Discovery",
        expanded=False
    ):

        render_live_job_discovery(user_id)

    st.divider()

    # ======================================================
    # SMART JOB ALERT ENGINE
    # ======================================================

    with st.expander(
        "🔔 Smart Job Alert Engine",
        expanded=False
    ):

        render_job_alert_engine(user_id)

    st.divider()

    # ======================================================
    # SAVED SEARCHES
    # ======================================================

    with st.expander(
        "🔖 Saved Searches Management",
        expanded=False
    ):

        render_saved_searches(user_id)

    st.divider()

    # ======================================================
    # MARKET INTELLIGENCE
    # ======================================================

    with st.expander(
        "📊 Job Market Intelligence",
        expanded=False
    ):

        render_market_intelligence(opportunities)

    st.divider()

    # ======================================================
    # SEARCH AND FILTER
    # ======================================================

    st.subheader("🔍 Search & Filter Opportunities")

    filtered_opportunities = filter_opportunities(
        opportunities
    )

    st.divider()

    # ======================================================
    # OPPORTUNITY CARDS
    # ======================================================

    st.subheader("📋 Your Saved Opportunities")

    render_opportunity_cards(
        user_id,
        filtered_opportunities
    )
