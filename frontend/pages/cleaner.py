"""
SwachhLoop SI — Cleaner Pages
===============================
    dashboard, my_tasks (and one task), map, task_history, notifications, profile
"""

import streamlit as st

from frontend.components import (
    card, empty, facts, page_header, priority_badge_html, profile, render_map,
    render_notifications, section, stats, status_badge_html, task_card,
)
from frontend.components.live import extra_photo, live_photo
from frontend.services.api_client import (
    get_tasks, get_task_by_id, start_task, finish_task,
    get_notifications, show_photo, show_extra_photo,
)
from frontend.services.location import directions_url

PRIORITY_ORDER = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}


def render() -> None:
    """Opens the page chosen in the menu."""
    user = st.session_state.get("user", {})
    page = st.session_state.get("current_page", "dashboard")

    if "selected_task" in st.session_state:
        _render_task_detail(st.session_state["selected_task"])
    elif page == "my_tasks":
        _render_my_tasks()
    elif page == "map":
        page_header("Map", "Where your tasks are.")
        render_map(_markers(get_tasks()), height=520)
    elif page == "task_history":
        _render_task_history()
    elif page == "notifications":
        render_notifications(get_notifications("cleaner"), "cleaner")
    elif page == "profile":
        _render_profile(user)
    else:
        _render_dashboard(user)


def _markers(tasks: list[dict]) -> list[dict]:
    return [{"lat": t["lat"], "lon": t["lon"], "type": t["priority"], "label": t["title"]} for t in tasks if t.get("lat")]


def _open_when_clicked(task: dict) -> None:
    if task_card(task):
        st.session_state["selected_task"] = task["id"]
        st.rerun()


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------

def _render_dashboard(user: dict) -> None:
    tasks = get_tasks(cleaner_id=user.get("id", "u002"))
    todo = sorted(
        (t for t in tasks if t["status"] in ("PENDING", "IN_PROGRESS")),
        key=lambda t: PRIORITY_ORDER.get(t["priority"], 9),
    )

    count = "no open tasks" if not todo else "1 open task" if len(todo) == 1 else f"{len(todo)} open tasks"
    page_header(f"Hello, {(user.get('name') or 'there').split()[0]}", f"You have {count}.")
    stats([
        ("Open tasks", len(todo)),
        ("Critical", sum(1 for t in todo if t["priority"] == "CRITICAL"), "bad"),
        ("High priority", sum(1 for t in todo if t["priority"] == "HIGH"), "warn"),
        ("Completed", sum(1 for t in tasks if t["status"] == "COMPLETED"), "good"),
    ])

    left, right = st.columns([1.25, 1], gap="medium")
    with left:
        section("Do these first")
        if not todo:
            empty("Nothing to do right now.")
        for task in todo[:3]:
            _open_when_clicked(task)
        if len(todo) > 3 and st.button("View all my tasks", key="goto_tasks_btn"):
            st.session_state["current_page"] = "my_tasks"
            st.rerun()
    with right:
        render_map(_markers(todo), height=300, title="Task map")


# ---------------------------------------------------------------------------
# Tasks
# ---------------------------------------------------------------------------

def _render_my_tasks() -> None:
    page_header("My tasks", "Most urgent first.")
    tasks = get_tasks()
    with st.container(key="filter"):
        status = st.selectbox(
            "Filter",
            options=["All", "PENDING", "IN_PROGRESS", "COMPLETED"],
            format_func=lambda s: {"PENDING": "Not started", "IN_PROGRESS": "In progress"}.get(s, s.capitalize()),
            label_visibility="collapsed",
            key="tasks_filter",
        )
    shown = [t for t in tasks if status in ("All", t["status"])]
    if not shown:
        empty("No tasks here.")
    for task in sorted(shown, key=lambda t: (PRIORITY_ORDER.get(t["priority"], 9), t["status"] != "IN_PROGRESS")):
        _open_when_clicked(task)


def _render_task_detail(task_id: str) -> None:
    task = get_task_by_id(task_id)
    if st.button("Back", icon=":material/arrow_back:", key="back_from_task"):
        del st.session_state["selected_task"]
        st.rerun()
    if not task:
        st.error(f"Task {task_id} not found.")
        return

    page_header(task["title"], f"Task #{task['id']} · {task['location']}")
    left, right = st.columns([1.25, 1], gap="medium")

    with left:
        _render_next_step(task)
        card(
            f"<p>{task['description']}</p>" + facts([
                ("Kind of waste", task["waste_type"]),
                ("Distance", task["distance"]),
                ("Estimated time", task["estimated_time"]),
                ("Assigned", task["assigned_at"]),
                ("Due by", task.get("due_at", "—")),
            ]),
            "Details",
        )

    with right:
        card(f'<div class="badges" style="margin:0;">{status_badge_html(task["status"])}{priority_badge_html(task["priority"])}</div>')
        show_photo(task.get("image_url"), "Reported photo")
        show_extra_photo(task.get("extra_image_url"))
        if task.get("lat"):
            render_map(
                [{"lat": task["lat"], "lon": task["lon"], "type": task["priority"], "label": task["location"]}],
                height=240,
                title="Location",
                show_legend=False,
            )


def _render_next_step(task: dict) -> None:
    """Only what the cleaner can do now."""
    if task["status"] == "PENDING":
        with st.container(key="panel_start"):
            navigate, start = st.columns(2)
            navigate.link_button("Get directions", directions_url(task), use_container_width=True)
            if start.button("Start cleaning", type="primary", use_container_width=True):
                result = start_task(task["id"])
                if result["success"]:
                    st.rerun()
                st.error(f"The task was not started. {result['message']}")

    elif task["status"] == "IN_PROGRESS":
        with st.container(key="panel_finish"):
            photo = live_photo("Live photo of the clean place *", key=f"after_photo_{task['id']}")
            extra = extra_photo(key=f"after_extra_{task['id']}")
            directions, submit = st.columns(2)
            directions.link_button("Get directions", directions_url(task), use_container_width=True)
            if submit.button("Submit cleanup", type="primary", use_container_width=True):
                if not photo:
                    st.warning("Please take a live photo of the clean place first.")
                    return
                with st.spinner("Sending your photo…"):
                    result = finish_task(task["id"], photo, extra)
                if result["success"]:
                    st.rerun()
                st.error(f"The cleanup was not submitted. {result['message']}")

    elif task["status"] == "COMPLETED":
        card("<p>Municipal staff check your photo. You are told if more work is needed.</p>", "Cleanup submitted", tone="good")
        show_photo(task.get("after_image_url"), "Your after-photo")
        show_extra_photo(task.get("after_extra_image_url"))


def _render_task_history() -> None:
    page_header("History", "Cleanups you have completed.")
    completed = [t for t in get_tasks() if t["status"] == "COMPLETED"]
    if not completed:
        empty("No completed tasks yet.")
    for task in completed:
        task_card(task, show_action=False)


def _render_profile(user: dict) -> None:
    profile(user, "Cleaner", [
        ("Employee ID", user.get("employee_id", "—")),
        ("Zone", user.get("ward", "—")),
        ("Phone", user.get("phone", "—")),
        ("Member since", user.get("joined", "—")),
        ("Tasks completed", sum(1 for t in get_tasks() if t["status"] == "COMPLETED")),
    ])
