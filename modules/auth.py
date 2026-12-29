
import streamlit as st
import bcrypt
import sqlite3

from database.db_manager import get_connection


def register_user(full_name, email, password):

    full_name = full_name.strip()
    email = email.strip().lower()

    if not full_name or not email or not password:
        return False, "All fields are required."

    if len(password) < 8:
        return False, "Password must contain at least 8 characters."

    hashed = bcrypt.hashpw(
        password.encode("utf-8"),
        bcrypt.gensalt()
    ).decode("utf-8")

    try:
        with get_connection() as conn:
            conn.execute(
                """
                INSERT INTO users (full_name, email, password)
                VALUES (?, ?, ?)
                """,
                (full_name, email, hashed)
            )
            conn.commit()

        return True, "Account created successfully!"

    except sqlite3.IntegrityError:
        return False, "Email already registered."


def authenticate_user(email, password):

    try:
        with get_connection() as conn:
            user = conn.execute(
                "SELECT * FROM users WHERE email = ?",
                (email.strip().lower(),)
            ).fetchone()

        if user and bcrypt.checkpw(
            password.encode("utf-8"),
            user["password"].encode("utf-8")
        ):
            return {
                "id": user["id"],
                "full_name": user["full_name"],
                "email": user["email"]
            }

        return None

    except (sqlite3.Error, ValueError):
        return None


def logout_user():

    st.session_state.logged_in = False
    st.session_state.user = None
    st.rerun()


def render_auth_page():

    st.title("🎯 ApplyWise")
    st.subheader("Your Job Application Management Platform")

    login_tab, signup_tab = st.tabs(["Login", "Create Account"])

    with login_tab:

        st.markdown("### Welcome Back")

        with st.form("login_form"):

            email = st.text_input("Email Address")
            password = st.text_input("Password", type="password")

            submit = st.form_submit_button("Login")

            if submit:

                user = authenticate_user(email, password)

                if user:
                    st.session_state.logged_in = True
                    st.session_state.user = user
                    st.rerun()

                else:
                    st.error("Invalid email or password.")

    with signup_tab:

        st.markdown("### Create Your Account")

        with st.form("signup_form"):

            name = st.text_input("Full Name")
            email = st.text_input("Email Address")
            password = st.text_input("Create Password", type="password")
            confirm = st.text_input("Confirm Password", type="password")

            submit = st.form_submit_button("Create Account")

            if submit:

                if password != confirm:
                    st.error("Passwords do not match.")

                else:
                    success, message = register_user(
                        name, email, password
                    )

                    if success:
                        st.success(message)
                    else:
                        st.error(message)
