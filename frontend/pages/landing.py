"""
SwachhLoop SI — Landing Page
===============================
Public-facing landing page. No authentication required.
Its look is in frontend/components/public_design.py.
"""

import html as escaping
import os

import streamlit as st

from backend.services.authorities import HIGHER_AUTHORITIES
from frontend.components.logo import logo_html
from frontend.components.public_design import LANDING_CSS, html, open_public_page
from frontend.components.terms import show_terms

STEPS = [
    ("Report", "Take a photo and add the place."),
    ("Assign", "Staff check it and send a cleaner."),
    ("Clean", "The cleaner adds an after photo."),
    ("Approve", "Staff compare both photos and tell you."),
]

# The defaults in backend/core/config.py. Change both together.
TIMES = [
    ("12 hours", "to clean up after you report."),
    ("48 hours", "for a dead animal."),
    ("7 days", "to reopen a report if the waste is still there."),
]

ROLES = [
    ("Citizen", "citizen"),
    ("Cleaner", "cleaner"),
    ("Municipal staff", "municipal_staff"),
    ("Admin", "admin"),
]

LINKS = '<nav><a href="#how">How it works</a><a href="#late">Deadlines</a><a href="#contact">Contact</a></nav>'


def render() -> None:
    """Render the SwachhLoop SI landing page."""
    if open_public_page(LANDING_CSS, "Sign in", "landing_top_login_btn", LINKS):
        _go_to_login()

    with st.container(key="land_hero"):
        html(
            '<div class="hero"><div class="pub-h" role="heading" aria-level="1">Report waste.<br>See it cleaned.</div>'
            "<p>Send a photo and follow it until the place is clean. For all of Keralam.</p></div>"
        )
        if st.button("Report waste", key="landing_report_btn"):
            _go_to_login("citizen")
        html(
            """
            <div class="glass light track" role="img" aria-label="Example of a report being cleaned">
            <div class="track-top"><div><b>Bags near the bus stand</b><span>Example report, Ward 7</span></div>
            <div><b>Due by 6:30 pm</b><span>Cleaner is on site</span></div></div>
            <ol class="stages"><li class="done">Reported</li><li class="done">Assigned</li><li class="now">Cleaning</li><li>Approved</li></ol>
            </div>
            """
        )

    steps = "".join(f"<li><b>{name}</b>{line}</li>" for name, line in STEPS)
    html(
        '<section class="glass light band rise" id="how"><div class="pub-h" role="heading" aria-level="2">'
        f'From photo to clean.</div><ol class="steps">{steps}</ol></section>'
    )
    times = "".join(f"<div><b>{time}</b><span>{line}</span></div>" for time, line in TIMES)
    html(
        '<section class="glass dark band rise" id="late"><div class="pub-h" role="heading" aria-level="2">'
        f'Every report has a deadline.</div><div class="times">{times}</div>'
        '<p class="late">If it is late, senior officers are told and you get the numbers to contact higher authorities.</p></section>'
    )

    with st.container(key="land_roles"):
        html('<div class="pub-h roles-h" role="heading" aria-level="2">Sign in as</div>')
        with st.container(key="land_role_row"):
            for label, role in ROLES:
                if st.button(label, key=f"role_cta_{role}"):
                    _go_to_login(role)

    with st.container(key="land_foot"):
        html(_footer())
        with st.container(key="land_legal"):
            html("<p>© 2026 SwachhLoop SI (Super Intelligence), Keralam</p>")
            if st.button("Terms and privacy", key="landing_terms_btn"):
                show_terms()


def _footer() -> str:
    helplines = "".join(
        f'<div><a href="{c.link}" target="_blank" rel="noopener">{c.channel} {c.number}</a><span>{c.name}</span></div>'
        for c in HIGHER_AUTHORITIES
    )
    return f"""
        <section class="foot" id="contact">
        <div><div class="brand">{logo_html()}SwachhLoop SI</div>
        <p>A student project for a cleaner Keralam. Not a government website.</p>{_own_contact()}</div>
        <div class="links"><strong>Explore</strong><a href="#how">How it works</a><a href="#late">Deadlines</a></div>
        <div><strong>Public helplines</strong><div class="lines">{helplines}</div></div>
        </section>
    """


def _own_contact() -> str:
    """The project's own email and phone, shown only when they are configured."""
    email = escaping.escape(os.environ.get("CONTACT_EMAIL", "").strip())
    phone = escaping.escape(os.environ.get("CONTACT_PHONE", "").strip())
    links = [f'<a href="mailto:{email}">{email}</a>'] if email else []
    if phone:
        links.append(f'<a href="tel:{phone.replace(" ", "")}">{phone}</a>')
    return f'<div class="links" style="margin-top:16px"><strong>Contact us</strong>{"".join(links)}</div>' if links else ""


def _go_to_login(role: str | None = None) -> None:
    st.session_state["current_page_root"] = "login"
    if role:
        st.session_state["login_hint_role"] = role
    st.rerun()
