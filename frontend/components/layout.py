"""
SwachhLoop SI — Menu of the Signed-in Pages
============================================
One menu: a glass rail at the side on laptops, a bar at the bottom on phones
(only the CSS differs). Phones also get a small bar at the top.
"""

import streamlit as st
from streamlit.components.v1 import html as run_script

from frontend.components.design_system import html, inject_app_css
from frontend.components.logo import logo_html

ROLE_LABELS = {
    "citizen": "Citizen",
    "cleaner": "Cleaner",
    "municipal_staff": "Municipal staff",
    "admin": "Admin",
}

# (page, icon from Material Symbols, label)
ROLE_NAV = {
    "citizen": [
        ("dashboard", "home", "Home"),
        ("report_waste", "add_a_photo", "Report waste"),
        ("my_complaints", "list_alt", "My reports"),
        ("nearby_issues", "location_on", "Nearby"),
        ("awareness", "eco", "Awareness"),
        ("notifications", "notifications", "Notifications"),
        ("profile", "person", "Profile"),
    ],
    "cleaner": [
        ("dashboard", "home", "Home"),
        ("my_tasks", "checklist", "My tasks"),
        ("map", "map", "Map"),
        ("task_history", "history", "History"),
        ("notifications", "notifications", "Notifications"),
        ("profile", "person", "Profile"),
    ],
    "municipal_staff": [
        ("dashboard", "home", "Home"),
        ("complaints", "list_alt", "Complaints"),
        ("waste_map", "map", "Waste map"),
        ("tasks", "checklist", "Tasks"),
        ("escalations", "priority_high", "Escalations"),
        ("analytics", "bar_chart", "Analytics"),
        ("notifications", "notifications", "Notifications"),
        ("profile", "person", "Profile"),
    ],
    "admin": [
        ("dashboard", "home", "Home"),
        ("users", "group", "Users"),
        ("escalations", "priority_high", "Escalations"),
        ("notifications", "notifications", "Notifications"),
        ("ai_monitoring", "monitoring", "SI monitoring"),
        ("knowledge_base", "menu_book", "Knowledge base"),
        ("audit_logs", "receipt_long", "Audit log"),
        ("settings", "settings", "Settings"),
    ],
}


def _open(page: str) -> None:
    st.session_state["current_page"] = page
    for key in ("selected_complaint", "selected_task", "report_success"):
        st.session_state.pop(key, None)
    st.rerun()


def _log_out() -> None:
    for key in list(st.session_state.keys()):
        del st.session_state[key]
    st.rerun()


def _start_at_the_top() -> None:
    """Streamlit keeps the scroll position when the page changes; a new page should start at its top."""
    shown = [st.session_state.get(k) for k in ("current_page", "selected_complaint", "selected_task", "report_success")]
    if st.session_state.get("_shown") != shown:
        st.session_state["_shown"] = shown
        st.session_state["_page_count"] = st.session_state.get("_page_count", 0) + 1
    # The changing number makes the browser run the script once per page.
    run_script(
        f"<script>/* {st.session_state['_page_count']} */"
        "parent.document.querySelector('[data-testid=stMain]').scrollTo(0, 0)</script>",
        height=0,
    )


def render_frame(role: str, user: dict) -> None:
    """Styles, menu and messages around every signed-in page."""
    from frontend.services.api_client import DEMO_MODE, count_unread

    inject_app_css()
    _start_at_the_top()
    unread = count_unread(role)
    current_page = st.session_state.get("current_page", "dashboard")
    brand = f'<div class="brand">{logo_html(on_dark=True)}SwachhLoop SI</div>'

    with st.container(key="rail"):
        place = next((user[k] for k in ("ward", "department") if user.get(k) not in (None, "", "—")), "")
        role_line = " · ".join(filter(None, (ROLE_LABELS.get(role, role), place)))
        html(
            f'{brand}<div class="me"><div class="avatar">{user.get("avatar_initials", "?")}</div>'
            f'<div>{user.get("name", "User")}<span>{role_line}</span></div></div>'
        )
        for page, icon, label in ROLE_NAV.get(role, []):
            if page == "notifications" and unread:
                label = f"{label} ({unread})"
            kind = "primary" if page == current_page else "secondary"
            if st.button(label, key=f"nav_{page}", icon=f":material/{icon}:", type=kind):
                _open(page)
        if st.button("Log out", key="sidebar_logout", icon=":material/logout:"):
            _log_out()

    with st.container(key="phone_bar"):
        html(brand)
        if st.button(str(unread or ""), key="phone_notifications", icon=":material/notifications:", help="Notifications"):
            _open("notifications")
        if st.button("", key="phone_logout", icon=":material/logout:", help="Log out"):
            _log_out()

    if DEMO_MODE:
        st.warning("Demo mode: everything shown here is sample data, and nothing you do is saved.")
    message = st.session_state.pop("flash", None)
    if message:
        st.success(message)
