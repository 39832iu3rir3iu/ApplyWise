
import streamlit as st
import sqlite3

from database.db_manager import get_connection


def get_user_profile(user_id):

    with get_connection() as conn:

        user = conn.execute(
            """
            SELECT id, full_name, email, phone, location,
                   target_role, skills, education,
                   linkedin, github, portfolio, about
            FROM users
            WHERE id = ?
            """,
            (user_id,)
        ).fetchone()

    return dict(user) if user else None


def update_user_profile(user_id, profile):

    try:

        with get_connection() as conn:

            conn.execute(
                """
                UPDATE users
                SET full_name = ?,
                    email = ?,
                    phone = ?,
                    location = ?,
                    target_role = ?,
                    skills = ?,
                    education = ?,
                    linkedin = ?,
                    github = ?,
                    portfolio = ?,
                    about = ?
                WHERE id = ?
                """,
                (
                    profile["full_name"],
                    profile["email"],
                    profile["phone"],
                    profile["location"],
                    profile["target_role"],
                    profile["skills"],
                    profile["education"],
                    profile["linkedin"],
                    profile["github"],
                    profile["portfolio"],
                    profile["about"],
                    user_id
                )
            )

            conn.commit()

        return True, "Profile updated successfully!"

    except sqlite3.IntegrityError:
        return False, "This email address is already registered."

    except sqlite3.Error:
        return False, "Unable to update profile. Please try again."


def render_profile(user_id):

    st.title("👤 My Professional Profile")

    st.caption(
        "Manage your personal information and professional details."
    )

    profile = get_user_profile(user_id)

    if not profile:
        st.error("User profile not found.")
        return

    with st.form("profile_form"):

        st.subheader("Personal Information")

        col1, col2 = st.columns(2)

        with col1:

            full_name = st.text_input(
                "Full Name",
                value=profile["full_name"] or ""
            )

            email = st.text_input(
                "Email Address",
                value=profile["email"] or ""
            )

            phone = st.text_input(
                "Phone Number",
                value=profile["phone"] or ""
            )

        with col2:

            location = st.text_input(
                "Location",
                value=profile["location"] or ""
            )

            target_role = st.text_input(
                "Target Job Role",
                value=profile["target_role"] or ""
            )

        st.divider()

        st.subheader("Education & Skills")

        education = st.text_area(
            "Education Details",
            value=profile["education"] or "",
            placeholder="Example: B.Tech Computer Science, 2023-2027"
        )

        skills = st.text_area(
            "Technical Skills",
            value=profile["skills"] or "",
            placeholder="Python, SQL, Excel, Power BI, Pandas..."
        )

        st.divider()

        st.subheader("Professional Links")

        col1, col2 = st.columns(2)

        with col1:

            linkedin = st.text_input(
                "LinkedIn Profile URL",
                value=profile["linkedin"] or ""
            )

            github = st.text_input(
                "GitHub Profile URL",
                value=profile["github"] or ""
            )

        with col2:

            portfolio = st.text_input(
                "Portfolio Website",
                value=profile["portfolio"] or ""
            )

        st.divider()

        st.subheader("About Me")

        about = st.text_area(
            "Professional Summary",
            value=profile["about"] or "",
            placeholder="Write a short introduction about yourself...",
            height=130
        )

        submitted = st.form_submit_button(
            "💾 Save Profile",
            use_container_width=True
        )

        if submitted:

            if not full_name.strip() or not email.strip():

                st.error("Name and email are required.")

            else:

                updated_profile = {
                    "full_name": full_name.strip(),
                    "email": email.strip().lower(),
                    "phone": phone.strip(),
                    "location": location.strip(),
                    "target_role": target_role.strip(),
                    "skills": skills.strip(),
                    "education": education.strip(),
                    "linkedin": linkedin.strip(),
                    "github": github.strip(),
                    "portfolio": portfolio.strip(),
                    "about": about.strip()
                }

                success, message = update_user_profile(
                    user_id,
                    updated_profile
                )

                if success:

                    st.session_state.user["full_name"] = (
                        updated_profile["full_name"]
                    )

                    st.session_state.user["email"] = (
                        updated_profile["email"]
                    )

                    st.success(message)
                    st.rerun()

                else:
                    st.error(message)
