"""
SwachhLoop SI — Login Page
============================
Shared login page for all roles.

Demo accounts are offered only on a local setup that seeds them.
"""

import streamlit as st

from frontend.components.public_design import LOGIN_CSS, html, open_public_page
from frontend.components.terms import show_terms
from frontend.services.api_client import authenticate_user, get_demo_users, register_citizen


ACCEPT_TERMS = "I agree to the terms and privacy notice"
TERMS_MISSING = "Please tick the box to agree to the terms first."


def render() -> None:
    """Render the shared SwachhLoop SI login page."""
    if open_public_page(LOGIN_CSS, "Home", "back_to_landing"):
        st.session_state["current_page_root"] = "landing"
        st.rerun()

    with st.container(key="login_page"), st.container(key="login_card"):
        html('<div class="pub-h login-h" role="heading" aria-level="1">Your account</div>')
        notice = st.session_state.pop("login_notice", None)
        if notice:
            st.warning(notice)

        sign_in, sign_up = st.tabs(["Sign in", "Create account"])
        with sign_in:
            _sign_in_form()
        with sign_up:
            _registration_form()

        if st.button("Read the terms and privacy notice", key="login_terms_btn"):
            show_terms()


def _sign_in_form() -> None:
    prefill = _demo_account_picker()
    with st.form("login_form"):
        email = st.text_input(
            "Email", value=prefill.get("email", ""), placeholder="you@example.com", key="login_email"
        )
        password = st.text_input(
            "Password", value=prefill.get("password", ""), type="password",
            placeholder="Enter your password", key="login_password",
        )
        accepted = st.checkbox(ACCEPT_TERMS, key="login_terms")
        submitted = st.form_submit_button("Sign in", use_container_width=True, type="primary")

    if not submitted:
        return
    if not email or not password:
        st.error("Please enter both email and password.")
        return
    if not accepted:
        st.error(TERMS_MISSING)
        return
    with st.spinner("Signing in… the server can take a minute to wake up."):
        result = authenticate_user(email.strip(), password)
    if result["success"]:
        user = result["user"]
        st.session_state["logged_in"] = True
        st.session_state["user"] = user
        st.session_state["role"] = user["role"]
        st.session_state["current_page"] = "dashboard"
        st.session_state["current_page_root"] = "app"
        st.rerun()
    st.error(result["message"])


def _demo_account_picker() -> dict:
    """Quick-fill for demo accounts. Returns {} when none are offered."""
    accounts = {u["role"]: u for u in get_demo_users()}
    hint = st.session_state.pop("login_hint_role", None) or st.session_state.pop("login_hint", None)
    if not accounts:
        return {}
    roles = list(accounts)
    if hint in accounts:
        # Kept in session state so the choice survives Streamlit's reruns.
        st.session_state["demo_user_select"] = hint
    role = st.selectbox(
        "Quick-fill demo account",
        roles,
        format_func=lambda r: f"{r.replace('_', ' ').title()} — {accounts[r]['name']}",
        key="demo_user_select",
    )
    return accounts[role]


def _registration_form() -> None:
    """Citizens create their own account; administrators create the others."""
    with st.form("register_form"):
        full_name = st.text_input("Full name", max_chars=255)
        email = st.text_input("Email", key="register_email")
        password = st.text_input("Password (at least 8 characters)", type="password", key="register_password")
        phone = st.text_input("Phone (optional)", max_chars=20)
        ward = st.text_input("Ward (optional)", max_chars=100)
        accepted = st.checkbox(ACCEPT_TERMS, key="register_terms")
        submitted = st.form_submit_button("Create account", use_container_width=True)
    if not submitted:
        return
    if len(full_name.strip()) < 2 or not email.strip() or len(password) < 8:
        st.error("Enter your name, email and a password of at least 8 characters.")
        return
    if not accepted:
        st.error(TERMS_MISSING)
        return
    result = register_citizen(full_name.strip(), email.strip(), password, phone.strip(), ward.strip())
    if result["success"]:
        st.success("Your account is ready. You can sign in now.")
    else:
        st.error(f"Your account was not created. {result['message']}")
