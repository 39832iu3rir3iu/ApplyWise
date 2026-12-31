
import streamlit as st
import bcrypt
import sqlite3
import re

from database.db_manager import get_connection


# ==================================================
# VALIDATION HELPERS
# ==================================================

def validate_email(email):

    if not isinstance(email, str):
        return False

    email = email.strip().lower()

    if len(email) > 254:
        return False

    pattern = r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$"

    return bool(re.fullmatch(pattern, email))


def validate_password(password):

    if not isinstance(password, str):
        return False, "Please enter a valid password."

    if len(password) < 8:
        return False, "Password must contain at least 8 characters."

    if len(password.encode("utf-8")) > 72:
        return False, "Password is too long. Maximum allowed is 72 bytes."

    return True, "Password is valid."


# ==================================================
# REGISTER USER
# ==================================================

def register_user(full_name, email, password):

    if not all(isinstance(value, str) for value in (
        full_name, email, password
    )):
        return False, "Please enter valid account details."

    full_name = full_name.strip()
    email = email.strip().lower()

    if not full_name or not email or not password:
        return False, "All fields are required."

    if len(full_name) > 100:
        return False, "Full name cannot exceed 100 characters."

    if not validate_email(email):
        return False, "Please enter a valid email address."

    password_valid, password_message = validate_password(password)

    if not password_valid:
        return False, password_message

    try:

        hashed = bcrypt.hashpw(
            password.encode("utf-8"),
            bcrypt.gensalt(rounds=12)
        ).decode("utf-8")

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

    except (sqlite3.Error, ValueError, TypeError):

        return False, "Unable to create account. Please try again."


# ==================================================
# AUTHENTICATE USER
# ==================================================

def authenticate_user(email, password):

    if not isinstance(email, str) or not isinstance(password, str):
        return None

    email = email.strip().lower()

    if not email or not password:
        return None

    if not validate_email(email):
        return None

    if len(password.encode("utf-8")) > 72:
        return None

    try:

        with get_connection() as conn:

            user = conn.execute(
                """
                SELECT id, full_name, email, password
                FROM users
                WHERE email = ?
                """,
                (email,)
            ).fetchone()

        if not user:
            return None

        stored_password = user["password"]

        if not isinstance(stored_password, str):
            return None

        password_matches = bcrypt.checkpw(
            password.encode("utf-8"),
            stored_password.encode("utf-8")
        )

        if password_matches:

            return {
                "id": user["id"],
                "full_name": user["full_name"],
                "email": user["email"]
            }

        return None

    except (sqlite3.Error, ValueError, TypeError, KeyError):
        return None


# ==================================================
# LOGOUT USER
# ==================================================

def logout_user():

    st.session_state.logged_in = False
    st.session_state.user = None

    st.rerun()


# ==================================================
# AUTHENTICATION PAGE
# ==================================================

def render_auth_page():

    st.title("🎯 ApplyWise")

    st.subheader(
        "Your Job Application Management Platform"
    )

    login_tab, signup_tab = st.tabs(
        ["Login", "Create Account"]
    )

    # ==================================================
    # LOGIN
    # ==================================================

    with login_tab:

        st.markdown("### Welcome Back")

        with st.form("login_form"):

            email = st.text_input(
                "Email Address",
                placeholder="Enter your email"
            )

            password = st.text_input(
                "Password",
                type="password",
                placeholder="Enter your password"
            )

            submit = st.form_submit_button(
                "Login",
                use_container_width=True
            )

            if submit:

                if not email.strip() or not password:

                    st.error("Please enter email and password.")

                else:

                    user = authenticate_user(
                        email,
                        password
                    )

                    if user:

                        st.session_state.user = user
                        st.session_state.logged_in = True

                        st.rerun()

                    else:

                        st.error(
                            "Invalid email or password."
                        )

    # ==================================================
    # SIGNUP
    # ==================================================

    with signup_tab:

        st.markdown("### Create Your Account")

        with st.form("signup_form"):

            name = st.text_input(
                "Full Name",
                placeholder="Enter your full name"
            )

            email = st.text_input(
                "Email Address",
                placeholder="Enter your email"
            )

            password = st.text_input(
                "Create Password",
                type="password",
                placeholder="Minimum 8 characters"
            )

            confirm = st.text_input(
                "Confirm Password",
                type="password",
                placeholder="Re-enter your password"
            )

            submit = st.form_submit_button(
                "Create Account",
                use_container_width=True
            )

            if submit:

                if not name.strip() or not email.strip() or not password:

                    st.error("All fields are required.")

                elif password != confirm:

                    st.error("Passwords do not match.")

                else:

                    success, message = register_user(
                        name,
                        email,
                        password
                    )

                    if success:

                        st.success(message)

                        st.info(
                            "Your account is ready. "
                            "Please login using your credentials."
                        )

                    else:

                        st.error(message)
