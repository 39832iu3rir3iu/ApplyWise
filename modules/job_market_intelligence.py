
import re
import logging
from collections import Counter

import pandas as pd
import streamlit as st

from database.db_manager import get_job_alert_history
from modules.profile import get_user_profile


logger = logging.getLogger(__name__)


# ==========================================================
# SAFE DATA HELPERS
# ==========================================================

def safe_text(value):
    """Convert different data types into safe text."""

    if value is None:
        return ""

    if isinstance(value, (list, tuple, set)):
        return ", ".join(str(item) for item in value)

    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass

    return str(value).strip()


def get_record_value(record, key, default=None):
    """Safely retrieve values from dict or SQLite Row."""

    if record is None:
        return default

    if isinstance(record, dict):
        return record.get(key, default)

    try:
        return record[key]
    except (KeyError, IndexError, TypeError):
        return default


def parse_skills(value):
    """Extract individual skills from different input formats."""

    if value is None:
        return []

    if isinstance(value, (list, tuple, set)):
        raw_skills = list(value)

    else:
        text_value = safe_text(value)

        if not text_value:
            return []

        raw_skills = re.split(
            r"[,;|\n]+",
            text_value
        )

    cleaned = []

    for skill in raw_skills:

        skill = safe_text(skill).lower()
        skill = re.sub(r"\s+", " ", skill)

        if skill and skill not in cleaned:
            cleaned.append(skill)

    return cleaned


def normalize_skill(skill):
    """Normalize common skill naming variations."""

    skill = safe_text(skill).lower()

    aliases = {
        "powerbi": "power bi",
        "power bi desktop": "power bi",
        "ms excel": "excel",
        "microsoft excel": "excel",
        "postgres": "postgresql",
        "ml": "machine learning",
        "ai": "artificial intelligence",
        "js": "javascript",
        "py": "python",
        "ms sql": "sql",
        "mysql database": "mysql",
    }

    return aliases.get(skill, skill)


def get_unique_skills(skills):
    """Normalize skills and remove duplicates."""

    result = []

    for skill in skills:

        normalized = normalize_skill(skill)

        if normalized and normalized not in result:
            result.append(normalized)

    return result


# ==========================================================
# ROLE CLASSIFICATION
# ==========================================================

ROLE_KEYWORDS = {

    "Data Analyst": [
        "data analyst",
        "data analytics",
        "analytics analyst",
        "business intelligence analyst",
        "bi analyst",
        "reporting analyst",
    ],

    "Data Scientist": [
        "data scientist",
        "machine learning scientist",
        "applied scientist",
    ],

    "Python Developer": [
        "python developer",
        "python engineer",
        "backend python",
    ],

    "Software Developer": [
        "software developer",
        "software engineer",
        "application developer",
    ],

    "Business Analyst": [
        "business analyst",
        "business analysis",
    ],

    "Power BI Developer": [
        "power bi developer",
        "bi developer",
        "powerbi developer",
    ],

    "Other Roles": [],
}


def classify_role(title):
    """Classify job title into a broad role category."""

    title = safe_text(title).lower()

    for role, keywords in ROLE_KEYWORDS.items():

        if any(keyword in title for keyword in keywords):
            return role

    return "Other Roles"


# ==========================================================
# PREPARE MARKET DATA
# ==========================================================

def prepare_market_data(records):
    """Convert database records into an analysis DataFrame."""

    if records is None:
        return pd.DataFrame()

    try:
        records = list(records)
    except TypeError:
        return pd.DataFrame()

    if not records:
        return pd.DataFrame()

    prepared_records = []

    for record in records:

        if isinstance(record, dict):
            prepared_records.append(record)

        else:
            try:
                prepared_records.append(dict(record))
            except (TypeError, ValueError):
                logger.warning(
                    "Skipping invalid job alert record."
                )

    if not prepared_records:
        return pd.DataFrame()

    df = pd.DataFrame(prepared_records)

    required_columns = [
        "job_title",
        "company_name",
        "location",
        "job_type",
        "salary",
        "required_skills",
        "job_description",
        "posted_date",
        "created_at",
        "source",
    ]

    for column in required_columns:

        if column not in df.columns:
            df[column] = ""

    # Clean text columns safely.
    for column in required_columns:

        if column not in ["created_at", "posted_date"]:

            df[column] = df[column].apply(safe_text)

    # Parse dates.
    df["created_at"] = pd.to_datetime(
        df["created_at"],
        errors="coerce"
    )

    df["posted_date_parsed"] = pd.to_datetime(
        df["posted_date"],
        errors="coerce"
    )

    df["analysis_date"] = (
        df["posted_date_parsed"]
        .fillna(df["created_at"])
    )

    # Role classification.
    df["role_group"] = df["job_title"].apply(
        classify_role
    )

    # Skill extraction.
    df["skill_list"] = df["required_skills"].apply(
        parse_skills
    )

    df["skill_list"] = df["skill_list"].apply(
        get_unique_skills
    )

    return df


# ==========================================================
# SKILL DEMAND ANALYSIS
# ==========================================================

def calculate_skill_demand(df):

    if df.empty or "skill_list" not in df.columns:

        return pd.DataFrame(
            columns=[
                "Skill",
                "Job Count",
                "Demand %"
            ]
        )

    counter = Counter()

    for skills in df["skill_list"]:

        for skill in skills:

            normalized = normalize_skill(skill)

            if normalized:
                counter[normalized] += 1

    if not counter:

        return pd.DataFrame(
            columns=[
                "Skill",
                "Job Count",
                "Demand %"
            ]
        )

    result = pd.DataFrame(
        counter.most_common(),
        columns=[
            "Skill",
            "Job Count"
        ]
    )

    total_jobs = max(len(df), 1)

    result["Demand %"] = (
        result["Job Count"] / total_jobs * 100
    ).round(1)

    return result


# ==========================================================
# PROFILE SKILLS
# ==========================================================

def get_profile_skills(user_id):
    """Retrieve and normalize skills from user profile."""

    try:

        profile = get_user_profile(user_id)

        if not profile:
            return []

        if isinstance(profile, dict):

            skills = profile.get("skills", "")

        else:

            skills = get_record_value(
                profile,
                "skills",
                ""
            )

        return get_unique_skills(
            parse_skills(skills)
        )

    except Exception:

        logger.exception(
            "Unable to retrieve profile skills."
        )

        return []


# ==========================================================
# SKILL GAP ANALYSIS
# ==========================================================

def calculate_skill_gap(market_skills, user_skills):

    market_set = set(
        get_unique_skills(market_skills)
    )

    user_set = set(
        get_unique_skills(user_skills)
    )

    matched = sorted(
        market_set.intersection(user_set)
    )

    missing = sorted(
        market_set.difference(user_set)
    )

    return matched, missing


# ==========================================================
# MARKET INSIGHTS
# ==========================================================

def generate_market_insights(df, skill_df):

    insights = []

    if df.empty:
        return insights

    insights.append(
        f"ApplyWise analysed {len(df)} collected job records."
    )

    # Top role.
    role_counts = df["role_group"].value_counts()

    if not role_counts.empty:

        top_role = role_counts.index[0]

        insights.append(
            f"Most represented role category: {top_role}."
        )

    # Top skill.
    if not skill_df.empty:

        top_skill = skill_df.iloc[0]["Skill"]

        insights.append(
            f"Most frequently recorded skill: {top_skill}."
        )

    # Top location.
    locations = (
        df["location"]
        .replace("", pd.NA)
        .dropna()
    )

    if not locations.empty:

        top_location = locations.value_counts().index[0]

        insights.append(
            f"Most represented location: {top_location}."
        )

    # Top company.
    companies = (
        df["company_name"]
        .replace("", pd.NA)
        .dropna()
    )

    if not companies.empty:

        top_company = companies.value_counts().index[0]

        insights.append(
            f"Company with most collected listings: {top_company}."
        )

    return insights


# ==========================================================
# FILTER HELPERS
# ==========================================================

def get_filter_options(series):

    values = []

    for value in series:

        value = safe_text(value)

        if value and value not in values:
            values.append(value)

    return sorted(values, key=str.lower)


# ==========================================================
# MARKET INTELLIGENCE PAGE
# ==========================================================

def render_market_intelligence(user_id):

    st.title("Job Market Intelligence")

    st.caption(
        "Understand job demand, popular skills, hiring locations "
        "and market trends using your collected job opportunities."
    )

    # ======================================================
    # LOAD DATABASE RECORDS
    # ======================================================

    try:

        records = get_job_alert_history(user_id)

        df = prepare_market_data(records)

    except Exception:

        logger.exception(
            "Unable to load market intelligence data."
        )

        st.error(
            "Market intelligence data could not be loaded."
        )

        st.info(
            "Please check the job alert history database "
            "and its available columns."
        )

        return

    if df.empty:

        st.info(
            "No job data is available yet. Use Smart Job Alerts "
            "to collect job opportunities first."
        )

        return

    # ======================================================
    # FILTERS
    # ======================================================

    st.divider()

    st.subheader("Market Filters")

    col1, col2 = st.columns(2)

    with col1:

        role_options = get_filter_options(
            df["role_group"]
        )

        selected_role = st.selectbox(
            "Select Job Role",
            ["All Roles"] + role_options,
            key="market_role_filter"
        )

    with col2:

        location_options = get_filter_options(
            df["location"]
        )

        selected_location = st.selectbox(
            "Select Location",
            ["All Locations"] + location_options,
            key="market_location_filter"
        )

    filtered_df = df.copy()

    if selected_role != "All Roles":

        filtered_df = filtered_df[
            filtered_df["role_group"] == selected_role
        ]

    if selected_location != "All Locations":

        filtered_df = filtered_df[
            filtered_df["location"] == selected_location
        ]

    if filtered_df.empty:

        st.warning(
            "No job records match the selected filters."
        )

        return

    # ======================================================
    # MARKET OVERVIEW
    # ======================================================

    st.divider()

    st.subheader("Market Overview")

    total_jobs = len(filtered_df)

    companies = filtered_df[
        "company_name"
    ].replace("", pd.NA).nunique()

    locations = filtered_df[
        "location"
    ].replace("", pd.NA).nunique()

    roles = filtered_df[
        "role_group"
    ].nunique()

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Collected Jobs",
        total_jobs
    )

    col2.metric(
        "Companies",
        companies
    )

    col3.metric(
        "Locations",
        locations
    )

    col4.metric(
        "Role Categories",
        roles
    )

    st.caption(
        "These metrics represent collected records in your account, "
        "not the entire job market."
    )

    # ======================================================
    # ROLE DEMAND
    # ======================================================

    st.divider()

    st.subheader("Role Demand Analysis")

    role_df = (
        filtered_df["role_group"]
        .value_counts()
        .reset_index()
    )

    role_df.columns = [
        "Job Role",
        "Job Count"
    ]

    col1, col2 = st.columns(2)

    with col1:

        st.bar_chart(
            role_df.set_index("Job Role")
        )

    with col2:

        st.dataframe(
            role_df,
            use_container_width=True,
            hide_index=True
        )

    # ======================================================
    # SKILL DEMAND
    # ======================================================

    st.divider()

    st.subheader("In-Demand Skills")

    skill_df = calculate_skill_demand(
        filtered_df
    )

    if skill_df.empty:

        st.warning(
            "Skill information is not available in the "
            "collected job records yet. Skill analysis will "
            "appear when the source provides skill data."
        )

    else:

        col1, col2 = st.columns(2)

        with col1:

            st.bar_chart(
                skill_df.head(15).set_index("Skill")[
                    "Job Count"
                ]
            )

        with col2:

            st.dataframe(
                skill_df.head(20),
                use_container_width=True,
                hide_index=True
            )

    # ======================================================
    # LOCATION INTELLIGENCE
    # ======================================================

    st.divider()

    st.subheader("Location Intelligence")

    location_df = (
        filtered_df["location"]
        .replace("", pd.NA)
        .dropna()
        .value_counts()
        .reset_index()
    )

    location_df.columns = [
        "Location",
        "Job Count"
    ]

    if location_df.empty:

        st.info(
            "Location information is unavailable."
        )

    else:

        col1, col2 = st.columns(2)

        with col1:

            st.bar_chart(
                location_df.head(15).set_index("Location")
            )

        with col2:

            st.dataframe(
                location_df,
                use_container_width=True,
                hide_index=True
            )

    # ======================================================
    # COMPANY HIRING ACTIVITY
    # ======================================================

    st.divider()

    st.subheader("Company Hiring Activity")

    company_df = (
        filtered_df["company_name"]
        .replace("", pd.NA)
        .dropna()
        .value_counts()
        .reset_index()
    )

    company_df.columns = [
        "Company",
        "Collected Jobs"
    ]

    if company_df.empty:

        st.info(
            "Company information is unavailable."
        )

    else:

        st.bar_chart(
            company_df.head(15).set_index("Company")
        )

        st.dataframe(
            company_df.head(20),
            use_container_width=True,
            hide_index=True
        )

    # ======================================================
    # JOB TYPE DISTRIBUTION
    # ======================================================

    st.divider()

    st.subheader("Job Type Distribution")

    job_type_df = (
        filtered_df["job_type"]
        .replace("", pd.NA)
        .dropna()
        .value_counts()
        .reset_index()
    )

    job_type_df.columns = [
        "Job Type",
        "Job Count"
    ]

    if job_type_df.empty:

        st.info(
            "Job type information is unavailable."
        )

    else:

        col1, col2 = st.columns(2)

        with col1:

            st.bar_chart(
                job_type_df.set_index("Job Type")
            )

        with col2:

            st.dataframe(
                job_type_df,
                use_container_width=True,
                hide_index=True
            )

    # ======================================================
    # SKILL GAP INTELLIGENCE
    # ======================================================

    st.divider()

    st.subheader("Your Skill Gap Intelligence")

    user_skills = get_profile_skills(user_id)

    if not user_skills:

        st.info(
            "Add skills to My Profile to compare your "
            "skills with collected market demand."
        )

    elif skill_df.empty:

        st.info(
            "Skill gap analysis will be available when "
            "job skill information is collected."
        )

    else:

        market_skills = skill_df["Skill"].tolist()

        matched, missing = calculate_skill_gap(
            market_skills,
            user_skills
        )

        col1, col2 = st.columns(2)

        with col1:

            st.markdown(
                "**Skills you already have**"
            )

            if matched:

                for skill in matched:
                    st.success(skill)

            else:

                st.write(
                    "No overlap found in the available records."
                )

        with col2:

            st.markdown(
                "**Skills appearing in collected job data**"
            )

            if missing:

                for skill in missing[:15]:
                    st.warning(skill)

            else:

                st.success(
                    "Your listed skills cover all recorded "
                    "market skills in this dataset."
                )

        st.caption(
            "This comparison uses available job records. "
            "It does not guarantee employment outcomes."
        )

    # ======================================================
    # JOB DISCOVERY TRENDS
    # ======================================================

    st.divider()

    st.subheader("Job Discovery Trends")

    trend_df = filtered_df.dropna(
        subset=["analysis_date"]
    ).copy()

    if trend_df.empty:

        st.info(
            "Date information is unavailable for trend analysis."
        )

    else:

        trend_df["Month"] = (
            trend_df["analysis_date"]
            .dt.to_period("M")
            .astype(str)
        )

        monthly = (
            trend_df.groupby("Month")
            .size()
            .reset_index(name="Collected Jobs")
            .sort_values("Month")
        )

        st.line_chart(
            monthly.set_index("Month")
        )

    # ======================================================
    # AUTOMATIC MARKET INSIGHTS
    # ======================================================

    st.divider()

    st.subheader("Market Insights")

    insights = generate_market_insights(
        filtered_df,
        skill_df
    )

    if insights:

        for insight in insights:
            st.info(insight)

    else:

        st.info(
            "More collected job data is needed for market insights."
        )

    # ======================================================
    # COLLECTED MARKET DATASET
    # ======================================================

    st.divider()

    st.subheader("Collected Market Dataset")

    display_columns = [
        "job_title",
        "company_name",
        "location",
        "job_type",
        "salary",
        "required_skills",
        "source",
        "created_at",
    ]

    display_columns = [
        column
        for column in display_columns
        if column in filtered_df.columns
    ]

    display_df = filtered_df[
        display_columns
    ].copy()

    st.dataframe(
        display_df,
        use_container_width=True,
        hide_index=True
    )

    # ======================================================
    # CSV EXPORT
    # ======================================================

    csv_data = display_df.to_csv(
        index=False
    ).encode("utf-8")

    st.download_button(
        label="Download Market Dataset CSV",
        data=csv_data,
        file_name="applywise_market_intelligence.csv",
        mime="text/csv",
        use_container_width=True
    )
