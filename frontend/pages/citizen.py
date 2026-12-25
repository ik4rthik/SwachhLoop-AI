"""
SwachhLoop SI — Citizen Pages
===============================
    dashboard, report_waste, my_complaints (and one complaint),
    nearby_issues, awareness, notifications, profile
"""

import datetime
from html import escape

import streamlit as st

from frontend.components import (
    card, complaint_card, empty, facts, page_header, priority_badge_html, profile,
    render_map, render_notifications, render_timeline, section, stats, status_badge_html,
)
from frontend.components.follow_up import render_deadline, render_higher_authorities, render_rechecks
from frontend.components.live import current_location, extra_photo, live_photo
from frontend.services.api_client import (
    get_complaints, get_complaint_by_id, submit_complaint, recheck_complaint,
    get_notifications, get_map_markers, get_awareness_content, show_photo, show_extra_photo,
    KERALA_TIME, _fmt_datetime,
)
from frontend.services.location import parse_coordinates

NOT_SURE = "Not sure"


def render() -> None:
    """Opens the page chosen in the menu."""
    user = st.session_state.get("user", {})
    page = st.session_state.get("current_page", "dashboard")

    if "selected_complaint" in st.session_state:
        _render_complaint_detail(st.session_state["selected_complaint"])
    elif page == "report_waste":
        _render_report_waste()
    elif page == "my_complaints":
        _render_my_complaints(user)
    elif page == "nearby_issues":
        _render_nearby_issues()
    elif page == "awareness":
        _render_awareness()
    elif page == "notifications":
        render_notifications(get_notifications("citizen"), "citizen")
    elif page == "profile":
        _render_profile(user)
    else:
        _render_dashboard(user)


def _go(page: str) -> None:
    st.session_state["current_page"] = page
    st.rerun()


def _open_when_clicked(complaint: dict) -> None:
    if complaint_card(complaint):
        st.session_state["selected_complaint"] = complaint["id"]
        st.rerun()


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------

def _render_dashboard(user: dict) -> None:
    complaints = get_complaints(citizen_id=user.get("id", "u001"))
    resolved = sum(1 for c in complaints if c["status"] == "RESOLVED")
    waiting = sum(1 for c in complaints if c["status"] == "SUBMITTED")

    page_header(f"Hello, {(user.get('name') or 'there').split()[0]}", "Seen waste somewhere? Report it and follow it until the place is clean.")
    if st.button("Report waste", type="primary", key="hero_report_btn"):
        _go("report_waste")

    stats([
        ("Your reports", len(complaints)),
        ("Waiting for review", waiting),
        ("In progress", len(complaints) - resolved - waiting, "warn"),
        ("Resolved", resolved, "good"),
    ])

    left, right = st.columns([1.25, 1], gap="medium")
    with left:
        section("Recent reports")
        if not complaints:
            empty("You have not reported anything yet.")
        for complaint in complaints[:3]:
            _open_when_clicked(complaint)
        if complaints and st.button("View all", key="view_all_complaints"):
            _go("my_complaints")
    with right:
        render_map(get_map_markers(), height=300, title="Nearby waste")
        card("<p>Keep wet, dry and hazardous waste apart before you hand it over.</p>", "Tip")


# ---------------------------------------------------------------------------
# Report Waste
# ---------------------------------------------------------------------------

def _render_report_waste() -> None:
    if st.session_state.get("report_success"):
        _render_receipt()
        return

    page_header("Report waste", "Municipal staff check your report and send a cleaner.")
    form, tips = st.columns([1.7, 1], gap="medium")
    with form, st.container(key="panel_report"):
        photo = live_photo("Live photo of the waste *", key="report_live_photo")
        extra = extra_photo(key="report_extra_photo")
        here = current_location("Where is it? *", key="report_current_location")
        place_column, gps_column = st.columns(2)
        location = place_column.text_input(
            "Or type the place", placeholder="e.g. Near the bus stand, Ward 7", max_chars=300, key="report_location_input",
            help="With your current location you can leave this empty, but a landmark helps the cleaner.",
        )
        coordinates = gps_column.text_input(
            "Or GPS coordinates",
            placeholder="e.g. 10.1667, 76.4333",
            key="report_coordinates_input",
            help="In Google Maps, press and hold on the spot and copy the two numbers. They are used instead of your current location.",
        )
        waste_type = st.selectbox(
            "Kind of waste",
            options=[
                NOT_SURE,
                "Mixed Municipal Waste",
                "Plastic Waste",
                "Organic / Food Waste",
                "Construction Debris",
                "Biomedical Waste",
                "Electronic Waste",
                "Hazardous Waste",
                "Dead Animal",
                "Other",
            ],
            key="report_waste_type",
        )
        description = st.text_area(
            "What do you see? *",
            placeholder="How much there is, exactly where, and any danger to health",
            height=120,
            key="report_description",
        )
        send, cancel = st.columns(2)
        submitted = send.button("Submit report", type="primary", use_container_width=True)
        if cancel.button("Cancel", use_container_width=True):
            _go("dashboard")

        if submitted:
            typed, coords_error = parse_coordinates(coordinates)
            coords = typed or here
            if photo is None:
                st.error("Please take a live photo of the waste first.")
            elif coords_error:
                st.error(coords_error)
            elif not coords and not location.strip():
                st.error("Please add the place: use your current location or type it.")
            elif not description.strip():
                st.error("Please write what you see before submitting.")
            else:
                with st.spinner("Submitting your report…"):
                    result = submit_complaint(
                        description=description.strip(),
                        location_label=location.strip(),
                        waste_type=None if waste_type == NOT_SURE else waste_type,
                        latitude=coords[0] if coords else None,
                        longitude=coords[1] if coords else None,
                        photo=photo,
                        extra_photo=extra,
                    )
                if result["success"]:
                    st.session_state["report_success"] = True
                    st.session_state["report_result"] = result
                    st.session_state["report_location"] = location.strip() or f"{coords[0]:.5f}, {coords[1]:.5f}"
                    st.rerun()
                st.error(f"Your report was not submitted. {result['message']}")
    with tips:
        card(
            "<ul><li>Stand at the place when you report.</li><li>Show the whole pile in the photo.</li><li>Name a landmark near it.</li>"
            "<li>Say if it blocks a road or drain.</li><li>Mention anything dangerous.</li></ul>",
            "A good report",
        )


def _render_receipt() -> None:
    result = st.session_state["report_result"]
    page_header("Report submitted", "Municipal staff will check it. You can follow it under My reports.")
    left, right = st.columns(2, gap="medium")
    with left:
        card(
            facts([
                ("Report number", f"#{result['complaint_id']}"),
                ("Status", status_badge_html("SUBMITTED")),
                ("Place", escape(st.session_state.get("report_location", "—"))),
                ("Photo", "Live photo and 1 from your device" if result.get("extra_photo_saved") else "Live photo"),
                ("Reported", _fmt_datetime(datetime.datetime.now(KERALA_TIME).isoformat())),
            ]),
            "Your report",
        )
    with right:
        card(
            "<ol><li>Staff check your report.</li><li>A cleaner is sent.</li><li>The cleaner adds a photo of the clean place.</li>"
            "<li>Staff compare the photos and tell you.</li></ol>",
            "What happens next",
        )

    with st.container(key="after_report"):
        another = st.button("Report another", type="primary")
        view = st.button("View my reports", key="receipt_view")
    if another or view:
        del st.session_state["report_success"]
        del st.session_state["report_result"]
        _go("my_complaints" if view else "report_waste")


# ---------------------------------------------------------------------------
# My Complaints
# ---------------------------------------------------------------------------

def _render_my_complaints(user: dict) -> None:
    page_header("My reports", "Everything you have reported.")
    complaints = get_complaints(citizen_id=user.get("id", "u001"))
    with st.container(key="filter"):
        status = st.selectbox(
            "Filter by status",
            options=["All", "SUBMITTED", "VALIDATED", "ASSIGNED", "CLEANING", "VERIFICATION", "RESOLVED", "ESCALATED"],
            format_func=str.capitalize,
            key="my_complaints_filter",
            label_visibility="collapsed",
        )

    shown = [c for c in complaints if status in ("All", c["status"])]
    if not shown:
        empty("No reports here.")
    for complaint in shown:
        _open_when_clicked(complaint)
    if st.button("Report waste", type="primary", key="my_complaints_report"):
        _go("report_waste")


def _render_complaint_detail(complaint_id: str) -> None:
    complaint = get_complaint_by_id(complaint_id)
    if st.button("Back", icon=":material/arrow_back:", key="back_from_detail"):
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
            render_higher_authorities(complaint)
        if complaint["status"] == "RESOLVED":
            card(
                f"<p>Cleaned on {complaint.get('completed_at', '—')} and checked by municipal staff.</p>",
                "Cleanup verified", tone="good",
            )
            show_photo(complaint.get("after_image_url"), "After cleanup")
            show_extra_photo(complaint.get("after_extra_image_url"))
            if complaint.get("can_recheck"):
                _render_recheck(complaint)
        card(
            f"<p>{complaint.get('description', '—')}</p>" + facts([
                ("Kind of waste", complaint.get("waste_type", "—")),
                ("Cleaner", complaint.get("assigned_cleaner") or "Not assigned yet"),
            ]),
            "Description",
        )
        show_photo(complaint.get("image_url"), "Reported photo")
        show_extra_photo(complaint.get("extra_image_url"))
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


def _render_recheck(complaint: dict) -> None:
    """Optional: confirm an approved cleanup, or reopen the report with a photo."""
    complaint_id = complaint["id"]
    reopening = f"recheck_open_{complaint_id}"
    with st.container(key="panel_recheck"):
        st.markdown(
            '<div class="card-h">Seen the place? (optional)</div>'
            "<div class=\"note\">You don't have to do anything. If the waste is still there, you can reopen this report until "
            f"<strong>{complaint['recheck_until']}</strong>.</div>",
            unsafe_allow_html=True,
        )

        if not st.session_state.get(reopening):
            dirty, clean = st.columns(2)
            if dirty.button("Waste is still there", key="recheck_dirty", use_container_width=True):
                st.session_state[reopening] = True
                st.rerun()
            if clean.button("It's clean", key="recheck_clean", use_container_width=True):
                _send_recheck(complaint_id, False, "Thank you for letting us know.")
            return

        photo = live_photo("New live photo of the place *", key=f"recheck_photo_{complaint_id}")
        extra = extra_photo(key=f"recheck_extra_{complaint_id}")
        note = st.text_area("What is still there? (optional)", max_chars=1000, key=f"recheck_note_{complaint_id}")
        send, cancel = st.columns(2)
        if send.button("Reopen this report", key="recheck_send", type="primary", use_container_width=True):
            if photo is None:
                st.warning("Please take a live photo, so staff can see the waste is still there.")
            else:
                _send_recheck(
                    complaint_id, True,
                    "Your report is open again. The cleaner, staff and senior officers have been told.",
                    note, photo, extra,
                )
        if cancel.button("Cancel", key="recheck_cancel", use_container_width=True):
            del st.session_state[reopening]
            st.rerun()


def _send_recheck(complaint_id: str, still_there: bool, thanks: str, note: str = "", photo=None, extra=None) -> None:
    with st.spinner("Sending your answer…"):
        result = recheck_complaint(complaint_id, still_there, note, photo, extra)
    if result["success"]:
        st.session_state.pop(f"recheck_open_{complaint_id}", None)
        st.session_state["flash"] = thanks
        st.rerun()
    st.error(f"Your answer was not saved. {result['message']}")


# ---------------------------------------------------------------------------
# Nearby, Awareness, Profile
# ---------------------------------------------------------------------------

def _render_nearby_issues() -> None:
    page_header("Nearby waste", "Places that people have reported.")
    render_map(get_map_markers(), height=460)
    section("Your open reports")
    active = [c for c in get_complaints() if c["status"] != "RESOLVED"]
    if not active:
        empty("You have no open reports.")
    for complaint in active:
        complaint_card(complaint, show_action=False)


def _render_awareness() -> None:
    page_header("Awareness", "Small habits that keep Keralam clean.")
    content = get_awareness_content()
    featured = [item for item in content if item.get("featured")][:2]
    for tab, suffix in zip(st.tabs(["English", "മലയാളം"]), ("", "_ml")):
        with tab:
            for column, item in zip(st.columns(len(featured) or 1, gap="medium"), featured):
                with column:
                    card(f"<p>{item['summary' + suffix]}</p>", item["title" + suffix])
            section("All topics" if not suffix else "എല്ലാ വിഷയങ്ങളും")
            for item in content:
                with st.expander(item["title" + suffix]):
                    st.markdown(item["summary" + suffix])
                    st.markdown("\n".join(f"- {point}" for point in item["content"]))


def _render_profile(user: dict) -> None:
    complaints = get_complaints(citizen_id=user.get("id"))
    profile(user, "Citizen", [
        ("Phone", user.get("phone", "—")),
        ("Ward", user.get("ward", "—")),
        ("Member since", user.get("joined", "—")),
        ("Reports", len(complaints)),
        ("Resolved", sum(1 for c in complaints if c["status"] == "RESOLVED")),
    ])
