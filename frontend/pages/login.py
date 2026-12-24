"""
SwachhLoop AI — Login Page
============================
Shared login page for all roles.

Demo accounts are offered only on a local setup that seeds them.
"""

import streamlit as st
from frontend.services.api_client import authenticate_user, get_demo_users, register_citizen


def render() -> None:
    """Render the shared SwachhLoop AI login page."""

    # Centre the login form
    _, centre, _ = st.columns([1, 1.4, 1])

    with centre:
        # Logo + heading
        st.markdown(
            """
            <div style="text-align:center;margin-bottom:2rem;">
                <div style="font-size:2.5rem;margin-bottom:0.5rem;">♻️</div>
                <div style="font-family:'Outfit',sans-serif;font-size:1.6rem;font-weight:700;color:#6B2737;">
                    SwachhLoop AI
                </div>
                <div style="font-size:0.85rem;color:#5a5a7a;margin-top:0.2rem;">
                    Sign in to your account
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.markdown('<div class="login-card">', unsafe_allow_html=True)

        notice = st.session_state.pop("login_notice", None)
        if notice:
            st.warning(notice)

        prefill = _demo_account_picker()

        # Login form
        with st.form("login_form"):
            email = st.text_input(
                "Email",
                value=prefill.get("email", ""),
                placeholder="you@example.com",
                key="login_email",
            )
            password = st.text_input(
                "Password",
                value=prefill.get("password", ""),
                type="password",
                placeholder="Enter your password",
                key="login_password",
            )

            submitted = st.form_submit_button(
                "Sign In →",
                use_container_width=True,
                type="primary",
            )

        # Handle login
        if submitted:
            if not email or not password:
                st.error("Please enter both email and password.")
            else:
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

        st.markdown("</div>", unsafe_allow_html=True)

        _registration_form()

    # Back to landing
    _, back_col, _ = st.columns([1, 1.4, 1])
    with back_col:
        if st.button("← Back to Home", key="back_to_landing"):
            st.session_state["current_page_root"] = "landing"
            st.rerun()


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
    with st.expander("New here? Create a citizen account"):
        with st.form("register_form"):
            full_name = st.text_input("Full name", max_chars=255)
            email = st.text_input("Email", key="register_email")
            password = st.text_input("Password (at least 8 characters)", type="password", key="register_password")
            phone = st.text_input("Phone (optional)", max_chars=20)
            ward = st.text_input("Ward (optional)", max_chars=100)
            submitted = st.form_submit_button("Create account", use_container_width=True)
        if not submitted:
            return
        if len(full_name.strip()) < 2 or not email.strip() or len(password) < 8:
            st.error("Enter your name, email and a password of at least 8 characters.")
            return
        result = register_citizen(full_name.strip(), email.strip(), password, phone.strip(), ward.strip())
        if result["success"]:
            st.success("Your account is ready. Sign in above.")
        else:
            st.error(f"Your account was not created. {result['message']}")
