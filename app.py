
import streamlit as st

from config import APP_NAME, APP_ICON

# ==================================================
# DATABASE
# ==================================================

from database.db_manager import (
    initialize_database,
    initialize_status_history_table
)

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
# GLOBAL UI STYLING
# ==================================================

def apply_global_styles():

    st.markdown(
        """
        <style>

        /* Main application background */

        .stApp {
            background-color: #F5F7FB;
        }

        /* Main content spacing */

        .block-container {
            padding-top: 2rem;
            padding-bottom: 2rem;
            max-width: 1450px;
        }

        /* Headings */

        h1, h2, h3 {
            color: #172B4D;
            font-weight: 700;
        }

        /* Paragraphs */

        p {
            color: #526078;
        }

        /* Sidebar */

        [data-testid="stSidebar"] {
            background-color: #14243A;
        }

        [data-testid="stSidebar"] * {
            color: #F1F5F9;
        }

        [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p {
            color: #D8E2F0;
        }

        /* Sidebar navigation */

        [data-testid="stSidebar"] .stRadio label {
            color: #F1F5F9;
        }

        /* Buttons */

        .stButton > button,
        .stDownloadButton > button {
            border-radius: 8px;
            border: 1px solid #D5DEEA;
            font-weight: 600;
            transition: 0.2s ease;
        }

        .stButton > button:hover,
        .stDownloadButton > button:hover {
            border-color: #2563EB;
            color: #2563EB;
        }

        /* Metrics */

        [data-testid="stMetric"] {
            background-color: white;
            border: 1px solid #E5EAF2;
            border-radius: 12px;
            padding: 16px;
            box-shadow: 0 2px 8px rgba(15, 23, 42, 0.04);
        }

        /* Dataframes */

        [data-testid="stDataFrame"] {
            border: 1px solid #E5EAF2;
            border-radius: 10px;
        }

        /* Inputs */

        .stTextInput input,
        .stTextArea textarea,
        .stSelectbox div[data-baseweb="select"] {
            border-radius: 8px;
        }

        /* Cards and containers */

        [data-testid="stVerticalBlockBorderWrapper"] {
            border-radius: 12px;
        }

        /* Dividers */

        hr {
            border-color: #E5EAF2;
        }

        /* Alerts */

        [data-testid="stAlert"] {
            border-radius: 10px;
        }

        /* Hide unnecessary Streamlit footer */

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
    initialize_status_history_table()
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
        st.rerun()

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

        render_reports(user_id)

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

    except Exception as error:

        st.error(
            "Application initialization failed."
        )

        st.exception(error)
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
            st.rerun()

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

    except Exception as error:

        st.error(
            f"Unable to load the {selected_page} page."
        )

        st.exception(error)


# ==================================================
# APPLICATION ENTRY POINT
# ==================================================

if __name__ == "__main__":
    main()
