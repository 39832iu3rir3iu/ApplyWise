
import logging

import streamlit as st

from config import APP_NAME, APP_ICON

# ==================================================
# LOGGING
# ==================================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

logger = logging.getLogger(__name__)

# ==================================================
# DATABASE
# ==================================================

from database.db_manager import initialize_database

# ==================================================
# AUTHENTICATION
# ==================================================

from modules.auth import (
    render_auth_page,
    logout_user
)

# ==================================================
# APPLICATION MODULES
# ==================================================

from modules.dashboard import render_dashboard
from modules.applications import render_applications
from modules.opportunities import render_opportunities
from modules.followups import render_followups
from modules.productivity import render_productivity

# ==================================================
# NOTIFICATIONS
# ==================================================

from modules.notifications import (
    render_notifications,
    initialize_notifications,
    get_notifications
)

# ==================================================
# RESUME AND CAREER
# ==================================================

from modules.resumes import render_resumes
from modules.resume_analyzer import render_resume_analyzer
from modules.career_insights import render_career_insights

# ==================================================
# ANALYTICS AND REPORTS
# ==================================================

from modules.analytics import render_analytics
from modules.reports import render_reports
from modules.profile import render_profile

# ==================================================
# JOB MARKET INTELLIGENCE
# ==================================================

from modules.job_market_intelligence import (
    render_market_intelligence
)


# ==================================================
# GLOBAL UI STYLING - DARK THEME
# ==================================================

def apply_global_styles():

    st.markdown(
        """
        <style>

        .stApp {
            background-color: #0E1117 !important;
            color: #F8FAFC !important;
        }

        [data-testid="stAppViewContainer"] {
            background-color: #0E1117 !important;
        }

        [data-testid="stHeader"] {
            background-color: #0E1117 !important;
        }

        .block-container {
            padding-top: 2rem;
            padding-bottom: 2rem;
            max-width: 1450px;
        }

        h1, h2, h3, h4, h5, h6 {
            color: #F8FAFC !important;
            font-weight: 700;
        }

        p, li {
            color: #D1D5DB;
        }

        /* SIDEBAR */

        [data-testid="stSidebar"] {
            background-color: #111827 !important;
        }

        [data-testid="stSidebar"] * {
            color: #F1F5F9;
        }

        [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p {
            color: #D1D5DB;
        }

        [data-testid="stSidebar"] .stRadio label {
            color: #F1F5F9 !important;
        }

        /* FORMS */

        [data-testid="stForm"] {
            background-color: #161B22 !important;
            border: 1px solid #30363D !important;
            border-radius: 12px;
            padding: 20px;
        }

        /* INPUTS */

        .stTextInput input,
        .stTextArea textarea,
        .stNumberInput input,
        .stDateInput input,
        .stTimeInput input {
            background-color: #161B22 !important;
            color: #F8FAFC !important;
            border: 1px solid #30363D !important;
            border-radius: 8px;
        }

        .stTextInput input::placeholder,
        .stTextArea textarea::placeholder {
            color: #9CA3AF !important;
        }

        /* SELECT BOXES */

        [data-baseweb="select"] > div {
            background-color: #161B22 !important;
            color: #F8FAFC !important;
            border-color: #30363D !important;
        }

        [data-baseweb="popover"] {
            background-color: #161B22 !important;
        }

        [role="option"] {
            background-color: #161B22 !important;
            color: #F8FAFC !important;
        }

        /* BUTTONS */

        .stButton > button,
        .stDownloadButton > button,
        .stFormSubmitButton > button {
            background-color: #6366F1 !important;
            color: #FFFFFF !important;
            border: 1px solid #6366F1 !important;
            border-radius: 8px;
            font-weight: 600;
            transition: 0.2s ease;
        }

        .stButton > button:hover,
        .stDownloadButton > button:hover,
        .stFormSubmitButton > button:hover {
            background-color: #4F46E5 !important;
            border-color: #818CF8 !important;
            color: #FFFFFF !important;
        }

        /* METRICS */

        [data-testid="stMetric"] {
            background-color: #161B22 !important;
            border: 1px solid #30363D !important;
            border-radius: 12px;
            padding: 16px;
            box-shadow: 0 2px 8px rgba(0, 0, 0, 0.2);
        }

        [data-testid="stMetricLabel"],
        [data-testid="stMetricValue"],
        [data-testid="stMetricDelta"] {
            color: #F8FAFC !important;
        }

        /* DATAFRAMES AND TABLES */

        [data-testid="stDataFrame"] {
            background-color: #161B22 !important;
            border: 1px solid #30363D !important;
            border-radius: 10px;
        }

        [data-testid="stTable"] {
            background-color: #161B22 !important;
        }

        /* CARDS AND CONTAINERS */

        [data-testid="stVerticalBlockBorderWrapper"] {
            background-color: #161B22 !important;
            border: 1px solid #30363D !important;
            border-radius: 12px;
        }

        /* TABS */

        .stTabs [data-baseweb="tab-list"] {
            background-color: transparent !important;
        }

        .stTabs [data-baseweb="tab"] {
            color: #D1D5DB !important;
        }

        .stTabs [aria-selected="true"] {
            color: #818CF8 !important;
        }

        /* CHECKBOX AND RADIO */

        .stCheckbox label,
        .stRadio label {
            color: #F1F5F9 !important;
        }

        /* EXPANDER */

        [data-testid="stExpander"] {
            background-color: #161B22 !important;
            border: 1px solid #30363D !important;
            border-radius: 10px;
        }

        /* ALERTS */

        [data-testid="stAlert"] {
            border-radius: 10px;
        }

        /* DIVIDERS */

        hr {
            border-color: #30363D !important;
        }

        /* FILE UPLOADER */

        [data-testid="stFileUploader"] {
            background-color: #161B22 !important;
            border: 1px solid #30363D !important;
            border-radius: 10px;
        }

        /* LINKS */

        a {
            color: #818CF8 !important;
        }

        /* FOOTER */

        footer {
            visibility: hidden;
        }

        </style>
        """,
        unsafe_allow_html=True
    )


# ==================================================
# INITIALIZE APPLICATION
# ==================================================

def initialize_app():

    initialize_database()
    initialize_notifications()


# ==================================================
# USER HELPERS
# ==================================================

def get_user_id(user):

    if isinstance(user, dict):
        return user.get("id")

    try:
        return user["id"]

    except (TypeError, KeyError, IndexError):
        return None


def get_user_name(user):

    if isinstance(user, dict):
        return user.get("full_name", "User")

    try:
        return user["full_name"]

    except (TypeError, KeyError, IndexError):
        return "User"


# ==================================================
# SIDEBAR NAVIGATION
# ==================================================

def render_sidebar(user, user_id):

    st.sidebar.title(f"{APP_ICON} {APP_NAME}")

    st.sidebar.caption(
        "Job Market Intelligence Platform"
    )

    st.sidebar.markdown("---")

    full_name = get_user_name(user)

    st.sidebar.markdown(
        f"### Welcome, {full_name}"
    )

    # Notification count

    try:

        notifications = get_notifications(user_id)

        unread_count = sum(
            1
            for notification in notifications
            if not notification["is_read"]
        )

    except Exception:

        logger.exception(
            "Unable to retrieve notification count."
        )

        unread_count = 0

    notification_label = (
        f"Notifications ({unread_count})"
        if unread_count > 0
        else "Notifications"
    )

    # Navigation

    pages = [
        "Dashboard",
        "Job Applications",
        "Job Opportunities",
        "Follow-up Tracker",
        "Productivity Tracker",
        notification_label,
        "Resume Management",
        "Resume Analyzer",
        "Career Insights",
        "Analytics",
        "Job Market Intelligence",
        "Reports & Export",
        "My Profile"
    ]

    selected_page = st.sidebar.radio(
        "MAIN MENU",
        pages,
        key="main_navigation"
    )

    st.sidebar.markdown("---")

    st.sidebar.caption(
        "ApplyWise | Your Career Companion"
    )

    if st.sidebar.button(
        "Logout",
        use_container_width=True
    ):

        logout_user()

    return selected_page


# ==================================================
# PAGE ROUTING
# ==================================================

def render_selected_page(selected_page, user, user_id):

    full_name = get_user_name(user)

    if selected_page == "Dashboard":

        render_dashboard(user_id, full_name)

    elif selected_page == "Job Applications":

        render_applications(user_id)

    elif selected_page == "Job Opportunities":

        render_opportunities(user_id)

    elif selected_page == "Follow-up Tracker":

        render_followups(user_id)

    elif selected_page == "Productivity Tracker":

        render_productivity(user_id)

    elif selected_page.startswith("Notifications"):

        render_notifications(user_id)

    elif selected_page == "Resume Management":

        render_resumes(user_id)

    elif selected_page == "Resume Analyzer":

        render_resume_analyzer(user_id)

    elif selected_page == "Career Insights":

        render_career_insights(user_id)

    elif selected_page == "Analytics":

        render_analytics(user_id)

    elif selected_page == "Job Market Intelligence":

        render_market_intelligence(user_id)

    elif selected_page == "Reports & Export":

        render_reports(user_id, full_name)

    elif selected_page == "My Profile":

        render_profile(user_id)

    else:

        st.warning("Please select a valid page.")


# ==================================================
# MAIN APPLICATION
# ==================================================

def main():

    st.set_page_config(
        page_title=f"{APP_NAME} | Job Application Manager",
        page_icon=APP_ICON,
        layout="wide",
        initial_sidebar_state="expanded"
    )

    apply_global_styles()

    # Initialize database

    try:

        initialize_app()

    except Exception:

        logger.exception(
            "Application initialization failed."
        )

        st.error(
            "Application initialization failed. "
            "Please check the application logs."
        )

        return

    # Authentication

    if (
        "user" not in st.session_state
        or not st.session_state.user
    ):

        render_auth_page()
        return

    user = st.session_state.user

    user_id = get_user_id(user)

    if user_id is None:

        st.error(
            "Unable to identify your account. "
            "Please log in again."
        )

        if st.button("Return to Login"):

            logout_user()

        return

    # Sidebar

    selected_page = render_sidebar(
        user,
        user_id
    )

    # Page rendering

    try:

        render_selected_page(
            selected_page,
            user,
            user_id
        )

    except Exception:

        logger.exception(
            "Unable to load page: %s",
            selected_page
        )

        st.error(
            f"Unable to load the {selected_page} page. "
            "Please try again or check the application logs."
        )


# ==================================================
# APPLICATION ENTRY POINT
# ==================================================

if __name__ == "__main__":

    main()
