"""
SwachhLoop SI — Admin Pages
============================
    dashboard, users, escalations (admins are the senior officers),
    notifications, ai_monitoring, knowledge_base, audit_logs, settings
"""

import streamlit as st

from frontend.components import card, facts, page_header, render_notifications, section, stats, table
from frontend.services.api_client import (
    API_BASE_URL,
    get_all_users, get_system_health, get_audit_log,
    get_notifications, check_backend_health, create_admin_user,
)
from frontend.pages.municipal_staff import render_complaint_detail, render_escalations

HEALTH_TONES = {"🟢": "good", "🟡": "warn", "🔴": "bad"}
SI_FEATURES = ("Photo Analysis", "Complaint Analysis", "Knowledge Search", "Route Optimizer")


def render() -> None:
    """Opens the page chosen in the menu."""
    page = st.session_state.get("current_page", "dashboard")

    if "selected_complaint" in st.session_state:
        render_complaint_detail(st.session_state["selected_complaint"])
    elif page == "escalations":
        render_escalations()
    elif page == "notifications":
        render_notifications(get_notifications("admin"), "admin")
    elif page == "users":
        _render_users()
    elif page == "ai_monitoring":
        _render_ai_monitoring()
    elif page == "knowledge_base":
        _render_knowledge_base()
    elif page == "audit_logs":
        _render_audit_logs()
    elif page == "settings":
        _render_settings()
    else:
        _render_dashboard()


def _health_table(services: list[dict]) -> None:
    table(["Service", "Status", "Response time"], [
        [s["service"], f'<span class="badge {HEALTH_TONES.get(s["icon"], "")}">{s["status"]}</span>', s["latency"]] for s in services
    ])


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------

def _render_dashboard() -> None:
    users = get_all_users()

    def count(role: str) -> int:
        return sum(1 for u in users if u["role"] == role)

    page_header("Admin", "People, system health and recent activity.")
    stats([
        ("People", len(users)),
        ("Citizens", count("Citizen")),
        ("Cleaners", count("Cleaner")),
        ("Municipal staff", count("Municipal Staff")),
        ("Admins", count("Admin")),
        ("Active", sum(1 for u in users if u["status"] == "Active"), "good"),
    ])

    left, right = st.columns(2, gap="medium")
    with left:
        section("System health")
        _health_table(get_system_health())
        if st.button("Check the backend now", key="health_check_btn"):
            with st.spinner("Checking…"):
                result = check_backend_health()
            if result["online"]:
                st.success(f"The backend answers. Status: {result['data'].get('status')}, version {result['data'].get('version')}.")
            else:
                st.warning(f"The backend cannot be reached: {result['error']}")
    with right:
        section("Recent activity")
        table(["Action", "By", "Time"], [[e["action"], e["user"], e["time"]] for e in get_audit_log()[:8]])


# ---------------------------------------------------------------------------
# Users
# ---------------------------------------------------------------------------

def _render_users() -> None:
    page_header("Users", "Everyone with an account.")
    users = get_all_users()
    with st.container(key="filter"):
        role = st.selectbox(
            "Filter by role",
            ["All", "Citizen", "Cleaner", "Municipal Staff", "Admin"],
            label_visibility="collapsed",
            key="user_role_filter",
        )
    table(["Name", "Email", "Role", "Ward", "Status", "Joined"], [
        [u["name"], u["email"], u["role"], u["ward"],
         f'<span class="badge {"good" if u["status"] == "Active" else "bad"}">{u["status"]}</span>', u["joined"]]
        for u in users if role in ("All", u["role"])
    ])

    with st.expander("Create an account"):
        with st.form("admin_create_user_form"):
            c_name, c_email = st.columns(2)
            with c_name:
                u_name = st.text_input("Full name", placeholder="e.g. Ramesh Kumar", key="admin_new_name")
            with c_email:
                u_email = st.text_input("Email", placeholder="e.g. ramesh@example.com", key="admin_new_email")

            c_pass, c_role = st.columns(2)
            with c_pass:
                u_pass = st.text_input("Temporary password", type="password", placeholder="At least 8 characters", key="admin_new_pass")
            with c_role:
                u_role = st.selectbox(
                    "Role", ["cleaner", "municipal_staff", "citizen", "admin"],
                    format_func=lambda r: r.replace("_", " ").capitalize(), key="admin_new_role",
                )

            c_emp, c_dept = st.columns(2)
            with c_emp:
                u_emp = st.text_input("Employee ID (optional)", placeholder="e.g. CLN-099", key="admin_new_emp")
            with c_dept:
                u_dept = st.text_input("Department or ward", placeholder="e.g. Zone A", key="admin_new_dept")

            if st.form_submit_button("Create account", type="primary"):
                if not u_name or not u_email or not u_pass:
                    st.error("Please fill in name, email and password.")
                elif len(u_pass) < 8:
                    st.error("Password must be at least 8 characters.")
                else:
                    res = create_admin_user({
                        "full_name": u_name.strip(),
                        "email": u_email.strip(),
                        "password": u_pass,
                        "role": u_role,
                        "employee_id": u_emp.strip() if u_emp else None,
                        "department": u_dept.strip() if u_dept else None,
                        "ward": u_dept.strip() if u_dept else None,
                    })
                    if res["success"]:
                        st.session_state["flash"] = f"Created {u_role} account for {u_email}."
                        st.rerun()
                    st.error(f"The account was not created. {res['message']}")


# ---------------------------------------------------------------------------
# SI Monitoring, Knowledge Base, Audit Log, Settings
# ---------------------------------------------------------------------------

def _render_ai_monitoring() -> None:
    page_header("SI monitoring", "What each automatic step uses today.")
    _health_table([s for s in get_system_health() if s["service"] in SI_FEATURES])
    card(
        "<p>Photo analysis sorts waste only when a trained model is connected. Until then, reports are read with keyword rules, "
        "routes are straight-line estimates, and municipal staff approve every cleanup themselves.</p>",
        "How to read this",
    )


def _render_knowledge_base() -> None:
    page_header("Knowledge base", "Rules and guidance for waste questions.")
    card(
        "<p>Uploading documents here is planned, not built yet. It is meant for:</p>"
        "<ul><li>Municipal waste policies</li><li>Awareness content in Malayalam and English</li>"
        "<li>State Pollution Control Board guidelines</li><li>Ward rules and contacts</li><li>Escalation procedures</li></ul>",
        "Planned",
    )


def _render_audit_logs() -> None:
    page_header("Audit log", "Who did what, and when.")
    table(["Action", "By", "Type", "Time"], [
        [e["action"], e["user"], e["type"].replace("_", " ").replace(".", " ").capitalize(), e["time"]] for e in get_audit_log()
    ])


def _render_settings() -> None:
    page_header("Settings", "How this website is connected.")
    health = check_backend_health()
    data = health.get("data", {})
    card(facts([
        ("Backend address", API_BASE_URL),
        ("Backend", "Online" if health["online"] else "Cannot be reached"),
        ("Environment", str(data.get("environment", "—")).capitalize()),
        ("Version", data.get("version", "—")),
    ]), "Connection")
    card(
        "<p>These are set by the developer today. Changing them on this page is planned:</p>"
        "<ul><li>Deadlines and priorities</li><li>Wards and zones</li><li>Notifications, such as Telegram</li><li>SI model</li></ul>",
        "Planned",
    )
