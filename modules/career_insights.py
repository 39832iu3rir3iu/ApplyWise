
import streamlit as st
import json

from pathlib import Path
from datetime import date

from database.db_manager import get_connection


ROADMAP_FILE = Path(__file__).resolve().parent.parent / "database" / "roadmap_progress.json"


SKILL_RESOURCES = {
    "Python": {
        "priority": "High",
        "topics": "Functions, OOP, file handling, libraries",
        "project": "Build a Data Cleaning Automation Tool",
        "resource": "https://docs.python.org/3/tutorial/"
    },
    "SQL": {
        "priority": "High",
        "topics": "Joins, subqueries, CTEs, window functions",
        "project": "Build a SQL Business Analysis Project",
        "resource": "https://www.w3schools.com/sql/"
    },
    "Excel": {
        "priority": "High",
        "topics": "Pivot Tables, XLOOKUP, charts, Power Query",
        "project": "Create an Interactive Sales Report",
        "resource": "https://support.microsoft.com/excel"
    },
    "Power BI": {
        "priority": "High",
        "topics": "Data modelling, DAX, Power Query, dashboards",
        "project": "Build an Executive Sales Dashboard",
        "resource": "https://learn.microsoft.com/power-bi/"
    },
    "Tableau": {
        "priority": "Medium",
        "topics": "Calculated fields, dashboards, visual analytics",
        "project": "Create a Business Performance Dashboard",
        "resource": "https://www.tableau.com/learn/training"
    },
    "Pandas": {
        "priority": "High",
        "topics": "DataFrames, grouping, merging, missing values",
        "project": "Perform E-commerce Data Analysis",
        "resource": "https://pandas.pydata.org/docs/"
    },
    "NumPy": {
        "priority": "Medium",
        "topics": "Arrays, indexing, broadcasting, calculations",
        "project": "Build a Numerical Data Analysis Notebook",
        "resource": "https://numpy.org/learn/"
    },
    "Statistics": {
        "priority": "High",
        "topics": "Probability, distributions, hypothesis testing",
        "project": "Analyze Customer Behaviour Patterns",
        "resource": "https://www.khanacademy.org/math/statistics-probability"
    },
    "Machine Learning": {
        "priority": "Medium",
        "topics": "Regression, classification, model evaluation",
        "project": "Build a Customer Churn Prediction Model",
        "resource": "https://scikit-learn.org/stable/user_guide.html"
    },
    "Git": {
        "priority": "Medium",
        "topics": "Commits, branches, merge, version control",
        "project": "Maintain a Project Portfolio on GitHub",
        "resource": "https://git-scm.com/doc"
    },
    "Data Visualization": {
        "priority": "High",
        "topics": "Chart selection, storytelling, visual design",
        "project": "Create a Data Storytelling Report",
        "resource": "https://www.storytellingwithdata.com/"
    },
    "Matplotlib": {
        "priority": "Medium",
        "topics": "Line charts, bar charts, subplots, customization",
        "project": "Create a Statistical Visualization Report",
        "resource": "https://matplotlib.org/stable/tutorials/"
    },
    "Seaborn": {
        "priority": "Medium",
        "topics": "Distribution plots, heatmaps, categorical plots",
        "project": "Explore a Dataset with Statistical Visualizations",
        "resource": "https://seaborn.pydata.org/tutorial.html"
    },
    "Communication": {
        "priority": "Medium",
        "topics": "Presentations, explaining insights, report writing",
        "project": "Present a Business Analysis Case Study",
        "resource": "https://www.toastmasters.org/"
    }
}


def get_progress(user_id):

    with get_connection() as conn:

        rows = conn.execute(
            """
            SELECT skill, completed
            FROM skill_progress
            WHERE user_id = ?
            """,
            (user_id,)
        ).fetchall()

    return {
        row["skill"]: bool(row["completed"])
        for row in rows
    }


def save_progress(user_id, skill, completed):

    with get_connection() as conn:

        conn.execute(
            """
            INSERT INTO skill_progress (
                user_id,
                skill,
                completed
            )
            VALUES (?, ?, ?)
            ON CONFLICT(user_id, skill)
            DO UPDATE SET completed = excluded.completed
            """,
            (user_id, skill, int(completed))
        )

        conn.commit()


def get_profile_target(user_id):

    with get_connection() as conn:

        row = conn.execute(
            """
            SELECT target_role, skills
            FROM users
            WHERE id = ?
            """,
            (user_id,)
        ).fetchone()

    return dict(row) if row else {}


def generate_roadmap(missing_skills):

    roadmap = []

    for skill in missing_skills:

        details = SKILL_RESOURCES.get(
            skill,
            {
                "priority": "Medium",
                "topics": f"Fundamentals and practical applications of {skill}",
                "project": f"Build a practical project using {skill}",
                "resource": "https://www.coursera.org/"
            }
        )

        roadmap.append({
            "skill": skill,
            "priority": details["priority"],
            "topics": details["topics"],
            "project": details["project"],
            "resource": details["resource"]
        })

    return roadmap


def render_career_insights(user_id):

    st.title("🚀 Career Insights & Skill Roadmap")

    st.caption(
        "Identify learning priorities and organize your career development."
    )

    profile = get_profile_target(user_id)

    target_role = profile.get("target_role") or "Not specified"

    st.subheader("Career Target")

    st.info(f"Your current target role: **{target_role}**")

    # Read latest analyzer result
    result = st.session_state.get("analysis_result")

    if not result:

        st.warning(
            "Complete a Resume Analyzer assessment first "
            "to generate a job-specific skill roadmap."
        )

        return

    missing_skills = result.get("missing_skills", [])

    matched_skills = result.get("matched_skills", [])

    st.divider()

    # Overview
    col1, col2, col3 = st.columns(3)

    col1.metric("Missing Skills", len(missing_skills))
    col2.metric("Matched Skills", len(matched_skills))
    col3.metric(
        "Skill Coverage",
        f"{result['skill_match']:.1f}%"
        if result["skill_match"] is not None
        else "N/A"
    )

    st.divider()

    st.subheader("Your Learning Roadmap")

    if not missing_skills:

        st.success(
            "No missing skills were detected by the current skill dictionary."
        )

        st.info(
            "Continue improving your practical knowledge and project experience."
        )

        return

    roadmap = generate_roadmap(missing_skills)

    progress = get_progress(user_id)

    completed_count = sum(
        progress.get(item["skill"], False)
        for item in roadmap
    )

    total_count = len(roadmap)

    percentage = (
        completed_count / total_count * 100
        if total_count else 0
    )

    st.subheader("Learning Progress")

    st.progress(int(percentage))

    st.write(
        f"Completed {completed_count} of {total_count} skill goals "
        f"({percentage:.1f}%)."
    )

    st.divider()

    st.subheader("Skill Development Plan")

    for index, item in enumerate(roadmap, start=1):

        skill = item["skill"]

        with st.container(border=True):

            st.markdown(f"### {index}. {skill}")

            st.caption(
                f"Priority: {item['priority']}"
            )

            st.write(f"**Topics to learn:** {item['topics']}")

            st.write(f"**Suggested project:** {item['project']}")

            st.link_button(
                "Open Learning Resource",
                item["resource"]
            )

            completed = st.checkbox(
                f"I have completed {skill}",
                value=progress.get(skill, False),
                key=f"skill_progress_{user_id}_{skill}"
            )

            if completed != progress.get(skill, False):

                save_progress(
                    user_id,
                    skill,
                    completed
                )

                st.rerun()

    st.divider()

    st.subheader("30 / 60 / 90 Day Career Plan")

    tab1, tab2, tab3 = st.tabs(
        ["First 30 Days", "Next 60 Days", "Next 90 Days"]
    )

    with tab1:

        st.markdown("**Foundation Building**")

        st.write("- Identify the most relevant missing skills.")
        st.write("- Learn fundamentals through structured resources.")
        st.write("- Complete small exercises.")
        st.write("- Document your learning.")

    with tab2:

        st.markdown("**Practical Implementation**")

        st.write("- Build projects using learned skills.")
        st.write("- Practice real-world datasets.")
        st.write("- Improve GitHub project documentation.")
        st.write("- Compare your work with job requirements.")

    with tab3:

        st.markdown("**Portfolio & Career Preparation**")

        st.write("- Finalize portfolio projects.")
        st.write("- Prepare project explanations.")
        st.write("- Practice technical interview questions.")
        st.write("- Review job requirements and update your resume.")
