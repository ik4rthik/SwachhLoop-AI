"""
SwachhLoop SI — Deadline & Recheck Components
================================================
Shows whether a report is late and what the citizen found when checking it.
"""

from html import unescape

import streamlit as st

from frontend.components.cards import card, section
from frontend.services.api_client import show_extra_photo, show_photo


def deadline_badge_html(complaint: dict) -> str:
    """A badge for late, reopened or citizen-confirmed reports, or nothing."""
    if complaint.get("is_overdue"):
        return '<span class="badge bad">Overdue</span>'
    if complaint.get("confirmed"):
        return '<span class="badge good">Confirmed by citizen</span>'
    if complaint.get("reopened_count") and complaint["status"] != "RESOLVED":
        return '<span class="badge warn">Reopened</span>'
    return ""


def render_deadline(complaint: dict) -> None:
    """One card saying when the report is due and what happened if that was missed."""
    if complaint["status"] == "RESOLVED" or not complaint.get("due_at"):
        return
    if complaint["is_overdue"]:
        title, tone = "Overdue", "bad"
        lines = [f"This was due by <strong>{complaint['due_at']}</strong>."]
        if complaint["escalated"]:
            lines.append("Senior officers have been told.")
    else:
        title, tone = f"Due by {complaint['due_at']}", ""
        lines = ["If it is late, senior officers are told automatically."]
    if complaint["reopened_count"]:
        lines.append(f"Reopened by the citizen: {complaint['reopened_count']} time(s).")
    earlier = complaint["missed_deadlines"] - (1 if complaint["escalated"] else 0)
    if earlier > 0:
        lines.append(f"Earlier deadlines missed: {earlier}.")
    card(f"<p>{'<br>'.join(lines)}</p>", title, tone=tone)


def render_higher_authorities(complaint: dict) -> None:
    """Who the citizen can contact about an overdue report, with a message to send."""
    contacts = complaint.get("higher_authorities")
    if not contacts:
        return
    rows = "".join(
        f'<li><a href="{c["link"]}" target="_blank" rel="noopener">{c["channel"]} {c["number"]}</a>'
        f'<b>{c["name"]}</b><span>{c["purpose"]}</span></li>'
        for c in contacts
    )
    with st.container(key="panel_contacts"):
        st.markdown(
            '<div class="card-h">Contact higher authorities</div>'
            '<div class="note">You can take this delay further yourself. SwachhLoop does not contact them for you.</div>'
            f'<ul class="contacts">{rows}</ul><div class="note">Message you can copy and send with your photo:</div>',
            unsafe_allow_html=True,
        )
        st.code(
            unescape(
                f"Waste reported on {complaint['reported_at']} has not been cleaned.\n"
                f"Place: {complaint['location']}\n"
                f"Problem: {complaint['title']}\n"
                f"It was due by {complaint['due_at']} (SwachhLoop report {complaint['id']}).\n"
                "Please take action."
            ),
            language=None,
            wrap_lines=True,
        )


def render_rechecks(complaint: dict) -> None:
    """What the citizen answered after each approved cleanup, newest first."""
    rechecks = complaint.get("rechecks") or []
    if not rechecks:
        return
    section("Citizen's checks")
    for check in rechecks:
        note = f"<p>{check['note']}</p>" if check["note"] else ""
        still_there = check["still_there"]
        card(
            f'{note}<div class="note">{check["time"]}</div>',
            "Waste is still there" if still_there else "It is clean",
            tone="bad" if still_there else "good",
        )
        if still_there:
            before, now = st.columns(2)
            with before:
                show_photo(check["after_image_url"], "Photo staff approved")
            with now:
                show_photo(check["image_url"], "Citizen's photo")
                show_extra_photo(check["extra_image_url"])
