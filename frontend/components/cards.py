"""
SwachhLoop SI — Shared Building Blocks
========================================
Headings, glass cards, number strips, and the rows for reports and tasks.
Values that come from people are already HTML-escaped by api_client.
"""

import re

import streamlit as st

from frontend.components.badges import priority_badge_html, status_badge_html
from frontend.components.design_system import html


def page_header(title: str, subtitle: str = "") -> None:
    below = f'<div class="page-sub">{subtitle}</div>' if subtitle else ""
    html(f'<div class="page-head"><div><div class="page-h" role="heading" aria-level="1">{title}</div>{below}</div></div>')


def section(title: str) -> None:
    html(f'<div class="sec-h" role="heading" aria-level="2">{title}</div>')


def card(body: str, title: str = "", tone: str = "") -> None:
    """A light glass card. Tones: "good", "bad", "empty"."""
    heading = f'<div class="card-h" role="heading" aria-level="3">{title}</div>' if title else ""
    html(f'<div class="card {tone}">{heading}{body}</div>')


def empty(message: str) -> None:
    card(message, tone="empty")


def facts(pairs: list[tuple[str, object]]) -> str:
    return '<dl class="facts">' + "".join(f"<dt>{name}</dt><dd>{value}</dd>" for name, value in pairs) + "</dl>"


def stats(numbers: list[tuple]) -> None:
    """One strip of (label, value) or (label, value, tone). Tones: "good", "warn", "bad"."""
    cells = "".join(
        f'<div class="{tone[0] if tone and value else ""}"><b>{value}</b><span>{label}</span></div>' for label, value, *tone in numbers
    )
    html(f'<div class="card stats">{cells}</div>')


def table(headings: list[str], rows: list[list]) -> None:
    head = "".join(f"<th>{h}</th>" for h in headings)
    body = "".join("<tr>" + "".join(f"<td>{cell}</td>" for cell in row) + "</tr>" for row in rows)
    card(f'<table class="grid"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>')


def profile(user: dict, role: str, pairs: list[tuple[str, object]]) -> None:
    page_header("Profile")
    card(
        f'<div class="who"><div class="avatar">{user.get("avatar_initials", "?")}</div><div><div class="row-t">{user.get("name", "—")}</div>'
        f'<div class="row-m">{user.get("email", "—")}</div><div class="badges"><span class="badge">{role}</span></div></div></div>'
    )
    card(facts(pairs), "Details")


def _row(key: str, title: str, meta: list, badges: str, button: str | None) -> bool:
    details = " · ".join(str(part) for part in meta if part)
    with st.container(key="row_" + re.sub(r"\W+", "_", key)):
        html(f'<div class="row-t">{title}</div><div class="row-m">{details}</div><div class="row-b">{badges}</div>')
        return bool(button) and st.button(button, key=f"btn_{key}", type="primary")


def complaint_card(
    complaint: dict, show_action: bool = True, action_label: str = "View details", place: str = "list"
) -> bool:
    """
    One report with its button. Returns True if the button was clicked.
    When one page shows the same complaint twice, give each list its own `place`.
    """
    from frontend.components.follow_up import deadline_badge_html

    return _row(
        f"{place}_{complaint['id']}_{action_label if show_action else 'plain'}",
        complaint["title"],
        [f"#{complaint['id']}", complaint["location"], complaint["reported_at"], complaint.get("assigned_cleaner") or "Not assigned"],
        status_badge_html(complaint.get("status", "SUBMITTED"))
        + deadline_badge_html(complaint)
        + priority_badge_html(complaint.get("priority", "LOW")),
        action_label if show_action else None,
    )


def task_card(task: dict, show_action: bool = True) -> bool:
    """One cleanup task with its button. Returns True if the button was clicked."""
    return _row(
        f"task_{task['id']}",
        task["title"],
        [f"Task #{task['id']}", task["location"], task["waste_type"], "" if task["distance"] == "—" else task["distance"], f"Due by {task['due_at']}" if task.get("due_at") else ""],
        status_badge_html(task.get("status", "PENDING")) + priority_badge_html(task.get("priority", "LOW")),
        "View task" if show_action else None,
    )


def ai_assessment_card(waste_type: str, confidence: int | None, priority: str, reason: str) -> None:
    """How the report was assessed. Without a confidence, no trained model was involved."""
    pairs = [("Waste type", waste_type), ("Priority", priority.title())]
    if confidence is not None:
        pairs.append(("Confidence", f"{confidence}%"))
    card(f"<p>{reason}</p>{facts(pairs)}", "SI assessment" if confidence is not None else "Initial assessment")
