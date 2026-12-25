"""
SwachhLoop SI — Municipal Staff Pages
======================================
    dashboard, complaints (and one complaint), waste_map, tasks, escalations,
    analytics, notifications, profile

The admin pages reuse render_complaint_detail and render_escalations.
"""

import streamlit as st

from frontend.components import (
    ai_assessment_card, card, complaint_card, empty, facts, page_header, priority_badge_html, profile,
    render_map, render_notifications, render_timeline, section, stats, status_badge_html, table, task_card,
)
from frontend.components.follow_up import render_deadline, render_rechecks
from frontend.services.api_client import (
    get_complaints, get_complaint_by_id, get_complaints_needing_attention, get_tasks,
    get_notifications, get_map_markers, get_municipal_stats,
    assign_complaint, update_complaint_status, get_cleaners, show_photo, show_extra_photo,
)

PRIORITY_ORDER = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}

STATUS_ACTIONS = {
    "VALIDATED": "Validate report",
    "RESOLVED": "Approve cleanup",
    "CLEANING": "Send back for cleaning",
    "ESCALATED": "Escalate",
}


def _hours(value: float | None) -> str:
    return "—" if value is None else f"{value}h"


def render() -> None:
    """Opens the page chosen in the menu."""
    user = st.session_state.get("user", {})
    page = st.session_state.get("current_page", "dashboard")

    if "selected_complaint" in st.session_state:
        render_complaint_detail(st.session_state["selected_complaint"])
    elif page == "complaints":
        _render_complaints()
    elif page == "waste_map":
        _render_waste_map()
    elif page == "tasks":
        _render_tasks()
    elif page == "escalations":
        render_escalations()
    elif page == "analytics":
        _render_analytics()
    elif page == "notifications":
        render_notifications(get_notifications("municipal_staff"), "municipal_staff")
    elif page == "profile":
        _render_profile(user)
    else:
        _render_dashboard(user)


def _open_when_clicked(complaint: dict, label: str, place: str) -> None:
    if complaint_card(complaint, action_label=label, place=place):
        st.session_state["selected_complaint"] = complaint["id"]
        st.rerun()


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------

def _render_dashboard(user: dict) -> None:
    numbers = get_municipal_stats()
    complaints = get_complaints()

    page_header("Operations", f"Welcome back, {(user.get('name') or 'there').split()[0]}.")
    stats([
        ("All reports", numbers["total_complaints"]),
        ("Waiting for review", numbers["pending"]),
        ("Overdue", numbers["overdue"], "bad"),
        ("Escalated", numbers["escalated"], "bad"),
        ("Resolved", numbers["resolved"], "good"),
    ])
    stats([
        ("Validated", numbers["validated"]),
        ("Assigned", numbers["assigned"]),
        ("Being cleaned", numbers["cleaning"]),
        ("To check", numbers["verification"]),
        ("Average time to clean", _hours(numbers["avg_resolution_hours"])),
    ])

    left, right = st.columns([1.25, 1], gap="medium")
    with left:
        section("Needs you now")
        queue = sorted(
            (c for c in complaints if c["status"] in ("SUBMITTED", "VALIDATED", "ESCALATED", "VERIFICATION")),
            key=lambda c: (PRIORITY_ORDER.get(c["priority"], 9), len(c["id"]), c["id"]),  # oldest first
        )[:4]
        if not queue:
            empty("Nothing is waiting for you.")
        for complaint in queue:
            _open_when_clicked(complaint, "Open", "queue")
    with right:
        render_map(get_map_markers(), height=300, title="Waste map")
        card(facts([("Available", numbers["cleaners_available"]), ("On a task", numbers["cleaners_on_task"])]), "Cleaners")

    if complaints:
        section("Latest reports")
        table(
            ["Report", "Number", "Status", "Reported"],
            [[c["title"], f"#{c['id']}", status_badge_html(c["status"]), c["reported_at"]] for c in complaints[:5]],
        )


# ---------------------------------------------------------------------------
# Complaints
# ---------------------------------------------------------------------------

def _render_complaints() -> None:
    page_header("Complaints", "Check, assign and follow every report.")
    complaints = get_complaints()
    lists = [
        ("All", "View", complaints),
        ("To review", "Validate", [c for c in complaints if c["status"] == "SUBMITTED"]),
        ("In progress", "View", [c for c in complaints if c["status"] not in ("SUBMITTED", "RESOLVED")]),
        ("Resolved", "View", [c for c in complaints if c["status"] == "RESOLVED"]),
    ]
    for tab, (name, label, items) in zip(st.tabs([name for name, _, _ in lists]), lists):
        with tab:
            if not items:
                empty("No reports here.")
            for complaint in items:
                _open_when_clicked(complaint, label, name)


def render_complaint_detail(complaint_id: str) -> None:
    complaint = get_complaint_by_id(complaint_id)
    if st.button("Back", icon=":material/arrow_back:", key="staff_back_btn"):
        del st.session_state["selected_complaint"]
        st.rerun()
    if not complaint:
        st.error(f"Complaint {complaint_id} not found.")
        return

    page_header(complaint["title"], f"#{complaint['id']} · {complaint['location']} · {complaint['reported_at']}")
    left, right = st.columns([1.25, 1], gap="medium")

    with left:
        if complaint.get("due_at"):
            render_deadline(complaint)
        _render_actions(complaint)
        card(
            f"<p>{complaint.get('description', '—')}</p>" + facts([
                ("Reported by", complaint["citizen_name"]),
                ("Cleaner", complaint.get("assigned_cleaner") or "Not assigned"),
                ("Cleaned", complaint.get("completed_at", "—")),
            ]),
            "Description",
        )
        ai_assessment_card(
            waste_type=complaint.get("waste_type", "Unknown"),
            confidence=complaint.get("ai_confidence"),
            priority=complaint.get("priority", "MEDIUM"),
            reason=complaint.get("ai_reason", "—"),
        )
        # Side by side, because staff compare them before approving
        before, after = st.columns(2)
        with before:
            show_photo(complaint.get("image_url"), "Reported photo")
            show_extra_photo(complaint.get("extra_image_url"))
        with after:
            show_photo(complaint.get("after_image_url"), "After cleanup", missing="Not taken yet.")
            show_extra_photo(complaint.get("after_extra_image_url"))
        render_rechecks(complaint)

    with right:
        card(f'<div class="badges" style="margin:0;">{status_badge_html(complaint["status"])}{priority_badge_html(complaint["priority"])}</div>')
        render_timeline(complaint.get("timeline", []))
        if complaint.get("lat"):
            render_map(
                [{"lat": complaint["lat"], "lon": complaint["lon"], "type": complaint["priority"], "label": complaint["location"]}],
                height=240,
                title="Location",
                show_legend=False,
            )


def _render_actions(complaint: dict) -> None:
    """Offer only the steps the backend allows for this complaint now."""
    complaint_id = complaint["id"]
    steps = complaint.get("next_statuses", [])
    if not complaint.get("can_assign") and not steps:
        return

    with st.container(key="panel_actions"):
        if complaint.get("can_assign"):
            cleaners = {c["id"]: c["name"] for c in get_cleaners()}
            if cleaners:
                cleaner_id = st.selectbox(
                    "Cleaner",
                    list(cleaners),
                    format_func=lambda i: f"{cleaners[i]} (ID #{i})",
                    key=f"assign_{complaint_id}",
                )
                if st.button("Assign cleaner", type="secondary" if complaint["status"] == "SUBMITTED" else "primary", key=f"assign_btn_{complaint_id}", use_container_width=True):
                    _finish_action(
                        assign_complaint(complaint_id, cleaner_id),
                        f"Complaint #{complaint_id} assigned to {cleaners[cleaner_id]}.",
                    )
            else:
                st.info("There are no active cleaners. An administrator can add one.")

        for status in steps:
            kind = "primary" if status == "RESOLVED" or (status == "VALIDATED" and complaint["status"] == "SUBMITTED") else "secondary"
            if st.button(STATUS_ACTIONS.get(status, status.title()), key=f"status_{status}_{complaint_id}", type=kind, use_container_width=True):
                _finish_action(
                    update_complaint_status(complaint_id, status),
                    f"Complaint #{complaint_id} is now {status.title()}.",
                )


def _finish_action(result: dict, success_message: str) -> None:
    if result["success"]:
        st.session_state["flash"] = success_message
        st.rerun()
    st.error(f"Nothing was changed. {result['message']}")


# ---------------------------------------------------------------------------
# Map, Tasks, Escalations, Analytics, Profile
# ---------------------------------------------------------------------------

def _render_waste_map() -> None:
    page_header("Waste map", "Every report that has a position.")
    with st.container(key="filter"):
        priority = st.selectbox(
            "Priority", ["All", "CRITICAL", "HIGH", "MEDIUM", "LOW"], format_func=str.capitalize, label_visibility="collapsed",
        )
    render_map(get_map_markers(None if priority == "All" else priority), height=520)


def _render_tasks() -> None:
    page_header("Tasks", "What the cleaners are working on.")
    tasks = get_tasks()
    if not tasks:
        empty("No tasks yet.")
    for task in tasks:
        task_card(task, show_action=False)


def render_escalations() -> None:
    page_header("Escalations", "Open reports that are overdue, reopened by the citizen, escalated or critical.")
    complaints = get_complaints_needing_attention()
    if not complaints:
        empty("Nothing needs attention.")
    for complaint in complaints:
        _open_when_clicked(complaint, "Manage", "escalations")


def _render_analytics() -> None:
    numbers = get_municipal_stats()
    total = numbers["total_complaints"]
    page_header("Analytics", "How well reports are being handled.")
    stats([
        ("All reports", total),
        ("Average time to clean", _hours(numbers["avg_resolution_hours"])),
        ("Resolved", f"{round(100 * numbers['resolved'] / total)}%" if total else "—", "good"),
    ])

    stages = [
        ("Waiting for review", "pending"), ("Validated", "validated"), ("Assigned", "assigned"), ("Being cleaned", "cleaning"),
        ("To check", "verification"), ("Escalated", "escalated"), ("Resolved", "resolved"),
    ]
    card(
        '<div class="bars">' + "".join(
            f'<span>{name}</span><i><b style="width:{100 * numbers[key] / total if total else 0:.1f}%"></b></i><strong>{numbers[key]}</strong>'
            for name, key in stages
        ) + "</div>",
        "Reports by stage",
    )


def _render_profile(user: dict) -> None:
    profile(user, "Municipal staff", [
        ("Department", user.get("department", "—")),
        ("Phone", user.get("phone", "—")),
        ("Employee ID", user.get("employee_id", "—")),
        ("Member since", user.get("joined", "—")),
    ])
