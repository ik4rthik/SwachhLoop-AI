"""
Drives the real Streamlit screens against the real API.

The browser's part is played by Streamlit's AppTest. The camera, the location
button and the file picker are replaced, because AppTest has none of them.
"""

import asyncio
import base64
import io
import re
from datetime import datetime, timedelta, timezone

import httpx
import pytest
import streamlit as st
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool
from streamlit.testing.v1 import AppTest

from backend.db.session import Base, get_db
from backend.main import app
from backend.models.user import UserRole
from backend.repositories.user_repo import create_user
from backend.services.auth_service import hash_password
from frontend.components import live
from tests.helpers import make_photo

PASSWORD = "testpass123"


class PickedFile(io.BytesIO):
    name = "photo.jpg"
    type = "image/jpeg"


@pytest.fixture
def api(tmp_path, monkeypatch):
    """The real app on its own database, reached through the frontend's httpx calls."""
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'ui.db'}", poolclass=NullPool)
    sessions = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False, autoflush=False)

    async def prepare():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with sessions() as db:
            for role in UserRole:
                await create_user(db, f"{role.value}@example.com", hash_password(PASSWORD), f"Test {role.value}", role)
            await db.commit()

    async def session_override():
        async with sessions() as db:
            try:
                yield db
                await db.commit()
            except Exception:
                await db.rollback()
                raise

    asyncio.run(prepare())
    monkeypatch.setitem(app.dependency_overrides, get_db, session_override)
    client = TestClient(app, raise_server_exceptions=False)

    def request(method, url, timeout=None, **kwargs):
        return client.request(method, url, **kwargs)

    monkeypatch.setattr(httpx, "request", request)
    monkeypatch.setattr(httpx, "get", lambda url, **kw: request("GET", url, **kw))
    return client


@pytest.fixture
def pick_photo(monkeypatch):
    """Answers for the camera, the location button and the file picker."""
    chosen = {"camera": None, "location": None, "upload": None}
    monkeypatch.setattr(live, "_device", lambda kind, **k: chosen[kind])
    monkeypatch.setattr(st, "file_uploader", lambda *a, **k: chosen["upload"])

    def pick(color, upload=None, location=None):
        chosen["camera"] = {"id": str(color), "photo": base64.b64encode(make_photo(color)).decode()} if color else None
        chosen["upload"] = PickedFile(make_photo(upload)) if upload else None
        chosen["location"] = location

    return pick


def ok(at: AppTest) -> AppTest:
    assert not at.exception, at.exception
    for block in at.markdown:
        # Markdown shows indented HTML after a blank line as code.
        leak = "<style" not in block.value and re.search(r"\n[ \t]*\n {4,}<.*", block.value)
        assert not leak, f"Raw HTML would be visible: {leak.group()!r}"
    return at


# What the app itself remembers between screens (widget values are not kept).
APP_STATE = (
    "current_page_root", "logged_in", "user", "role", "access_token", "current_page",
    "selected_complaint", "selected_task", "report_success", "report_result", "report_location",
)


def next_screen(at: AppTest) -> AppTest:
    """
    Open the screen the app moved to. AppTest keeps widgets of the previous
    screen after st.rerun(), which a browser would have removed.
    """
    fresh = AppTest.from_file("../frontend/app.py", default_timeout=20)
    for key in APP_STATE:
        if key in at.session_state:
            fresh.session_state[key] = at.session_state[key]
    return ok(fresh.run())


def sign_in(role: str) -> AppTest:
    at = AppTest.from_file("../frontend/app.py", default_timeout=20)
    at.session_state["current_page_root"] = "login"
    ok(at.run())
    at.text_input(key="login_email").input(f"{role}@example.com")
    at.text_input(key="login_password").input(PASSWORD)
    at.checkbox(key="login_terms").check()
    next(b for b in at.button if b.label == "Sign in").click()
    ok(at.run())
    assert at.session_state["logged_in"], [e.value for e in at.error]
    return next_screen(at)


def press(at: AppTest, label: str, stay: bool = False) -> AppTest:
    """Click a button. Use stay=True when the same screen should answer."""
    matches = [b for b in at.button if label in b.label]
    assert matches, f"No button {label!r} in {[b.label for b in at.button]}"
    ok(matches[0].click().run())
    return at if stay else next_screen(at)


def press_nav(at: AppTest, page: str) -> AppTest:
    ok(at.button(key=f"nav_{page}").click().run())
    return next_screen(at)


def page_text(at: AppTest) -> str:
    return "\n".join(m.value for m in at.markdown)


def fill_report(at: AppTest, description="Plastic heap <b>by the drain</b>") -> None:
    at.text_input(key="report_location_input").input("Kalady Junction")
    at.text_input(key="report_coordinates_input").input("10.1700, 76.4400")
    at.text_area(key="report_description").input(description)


def test_whole_loop_through_the_screens(api, pick_photo):
    # Citizen reports with a photo
    citizen = press(sign_in("citizen"), "Report waste")
    pick_photo((150, 80, 40), upload=(10, 10, 10))
    fill_report(citizen)
    citizen = press(citizen, "Submit report")
    assert "Report submitted" in page_text(citizen)
    assert "Live photo and 1 from your device" in page_text(citizen)

    # Staff see the escaped text, then validate and assign
    staff = press(press(sign_in("municipal_staff"), "Complaints"), "View")
    assert "Kalady Junction" in page_text(staff)
    assert "&lt;b&gt;by the drain" in page_text(staff)
    assert "<b>by the drain" not in page_text(staff)
    assert not [b for b in staff.button if "Approve" in b.label]
    staff = press(press(staff, "Validate report"), "Assign cleaner")
    assert "Test cleaner" in page_text(staff)

    # Cleaner starts, cannot finish without a photo, then finishes with one
    cleaner = press(press(sign_in("cleaner"), "My tasks"), "View task")
    cleaner = press(cleaner, "Start cleaning")
    pick_photo(None, upload=(30, 170, 60))  # an uploaded photo alone is not enough
    press(cleaner, "Submit cleanup", stay=True)
    assert any("take a live photo" in w.value for w in cleaner.warning)
    pick_photo((30, 170, 60))
    cleaner = press(cleaner, "Submit cleanup")
    assert "Cleanup submitted" in page_text(cleaner)

    # Staff approve; the citizen sees the result
    press(next_screen(staff), "Approve cleanup")
    citizen = press(press(sign_in("citizen"), "My reports"), "View details")
    assert "Cleanup verified" in page_text(citizen)

    token = api.post("/api/auth/login", json={"email": "citizen@example.com", "password": PASSWORD}).json()["access_token"]
    saved = api.get("/api/complaints", headers={"Authorization": f"Bearer {token}"}).json()[0]
    assert saved["status"] == "RESOLVED"
    assert (saved["latitude"], saved["longitude"]) == (10.17, 76.44)
    assert saved["image_url"] and saved["after_image_url"]


def test_citizen_reopens_then_confirms(api, pick_photo):
    def clean_and_approve(cleaner, staff, start):
        cleaner = press(press(cleaner, "My tasks"), "View task")
        if start:
            cleaner = press(cleaner, "Start cleaning")
        pick_photo((30, 170, 60))
        press(cleaner, "Submit cleanup")
        press(press(press(staff, "Complaints"), "View"), "Approve cleanup")

    citizen = press(sign_in("citizen"), "Report waste")
    pick_photo((150, 80, 40))
    fill_report(citizen)
    press(citizen, "Submit report")
    staff = press(press(sign_in("municipal_staff"), "Complaints"), "View")
    assert "Due by" in page_text(staff)
    press(press(staff, "Validate report"), "Assign cleaner")
    clean_and_approve(sign_in("cleaner"), sign_in("municipal_staff"), start=True)

    # "Still there" needs a photo, then reopens the report
    citizen = press(press(sign_in("citizen"), "My reports"), "View details")
    assert "Seen the place? (optional)" in page_text(citizen)
    pick_photo(None)
    press(citizen, "still there", stay=True)
    press(citizen, "Reopen this report", stay=True)
    assert any("take a live photo" in w.value for w in citizen.warning)
    pick_photo((90, 50, 20))
    citizen.text_area[0].input("Bags <b>remain</b>")
    citizen = press(citizen, "Reopen this report")
    assert "Seen the place? (optional)" not in page_text(citizen)
    assert "Waste is still there" in page_text(citizen)

    # Staff and the senior officer both see the evidence, escaped
    for role in ("municipal_staff", "admin"):
        officer = press(press(sign_in(role), "Escalations"), "Manage")
        assert "Reopened by the citizen: 1" in page_text(officer)
        assert "Bags &lt;b&gt;remain" in page_text(officer)
        assert "<b>remain" not in page_text(officer)

    clean_and_approve(sign_in("cleaner"), sign_in("municipal_staff"), start=False)
    citizen = press(press(sign_in("citizen"), "My reports"), "View details")
    citizen = press(citizen, "It's clean")
    assert "Seen the place? (optional)" not in page_text(citizen)
    assert "It is clean" in page_text(citizen)


def test_overdue_report_shows_who_to_contact(api, pick_photo, monkeypatch):
    citizen = press(sign_in("citizen"), "Report waste")
    pick_photo((150, 80, 40))
    fill_report(citizen)
    press(citizen, "Submit report")
    citizen = press(press(sign_in("citizen"), "My reports"), "View details")
    assert "Contact higher authorities" not in page_text(citizen)

    monkeypatch.setattr("backend.services.follow_up._now", lambda: datetime.now(timezone.utc) + timedelta(hours=13))
    citizen = press(press(sign_in("citizen"), "My reports"), "View details")
    assert "Overdue" in page_text(citizen)
    for number in ("8078066060", "1800 425 0238", "1969", "9446700800"):
        assert number in page_text(citizen)
    assert "has not been cleaned" in citizen.code[0].value

    officer = press(press(sign_in("municipal_staff"), "Complaints"), "View")
    assert "Contact higher authorities" not in page_text(officer)


def test_report_needs_a_live_photo_and_a_place(api, pick_photo):
    def answer(at):
        press(at, "Submit report", stay=True)
        return [e.value for e in at.error]

    citizen = press(sign_in("citizen"), "Report waste")
    pick_photo(None, upload=(10, 10, 10))
    fill_report(citizen)
    assert "live photo" in answer(citizen)[0]
    pick_photo((150, 80, 40))
    citizen.text_input(key="report_location_input").input("")
    citizen.text_input(key="report_coordinates_input").input("")
    assert "add the place" in answer(citizen)[0]

    # The current location is enough; typed coordinates are used instead of it
    pick_photo((150, 80, 40), location={"lat": 10.1661, "lon": 76.4377, "accuracy": 12})
    assert "Report submitted" in page_text(press(citizen, "Submit report"))
    citizen = press(sign_in("citizen"), "Report waste")
    fill_report(citizen)
    press(citizen, "Submit report")
    token = api.post("/api/auth/login", json={"email": "citizen@example.com", "password": PASSWORD}).json()["access_token"]
    saved = api.get("/api/complaints", headers={"Authorization": f"Bearer {token}"}).json()
    assert sorted((c["latitude"], c["location_label"]) for c in saved) == [(10.1661, None), (10.17, "Kalady Junction")]


def test_failed_report_is_not_shown_as_success(api, pick_photo, monkeypatch):
    citizen = press(sign_in("citizen"), "Report waste")
    pick_photo((150, 80, 40))
    fill_report(citizen)

    def offline(*args, **kwargs):
        raise httpx.ConnectError("offline")

    monkeypatch.setattr(httpx, "request", offline)
    press(citizen, "Submit report", stay=True)
    assert any("was not submitted" in e.value for e in citizen.error)
    assert "Report submitted" not in page_text(citizen)
    assert citizen.text_area(key="report_description").value  # what they typed is kept


def test_offline_pages_show_an_error_not_sample_data(api, monkeypatch):
    citizen = sign_in("citizen")

    def offline(*args, **kwargs):
        raise httpx.ConnectError("offline")

    monkeypatch.setattr(httpx, "request", offline)
    citizen.session_state["current_page"] = "my_complaints"
    citizen = next_screen(citizen)
    assert any("Cannot reach" in e.value for e in citizen.error)
    assert "CMP-2024" not in page_text(citizen)


def test_wrong_password_and_sign_up(api):
    at = AppTest.from_file("../frontend/app.py", default_timeout=20)
    at.session_state["current_page_root"] = "login"
    ok(at.run())
    assert at.text_input(key="login_password").value == ""  # nothing is pre-filled
    at.text_input(key="login_email").input("citizen@example.com")
    at.text_input(key="login_password").input("nope")
    press(at, "Sign in", stay=True)
    assert ["agree to the terms" in e.value for e in at.error] == [True]  # nothing was sent
    at.checkbox(key="login_terms").check()
    press(at, "Sign in", stay=True)
    assert [e.value for e in at.error] == ["Invalid email or password."]

    next(t for t in at.text_input if t.label == "Full name").input("New Person")
    at.text_input(key="register_email").input("new@example.com")
    at.text_input(key="register_password").input("long-enough")
    press(at, "Create account", stay=True)
    assert any("agree to the terms" in e.value for e in at.error)
    at.checkbox(key="register_terms").check()
    press(at, "Create account", stay=True)
    assert any("account is ready" in s.value for s in at.success)
    login = api.post("/api/auth/login", json={"email": "new@example.com", "password": "long-enough"})
    assert login.status_code == 200


def test_chosen_demo_role_survives_reruns(monkeypatch):
    from frontend.pages import login

    monkeypatch.setattr(login, "get_demo_users", lambda: [
        {"role": r.value, "name": r.value, "email": f"{r.value}@example.com", "password": PASSWORD}
        for r in UserRole
    ])
    at = AppTest.from_file("../frontend/app.py", default_timeout=20)
    at.session_state["current_page_root"] = "login"
    at.session_state["login_hint_role"] = "municipal_staff"
    ok(at.run())
    ok(at.run())
    assert at.text_input(key="login_email").value == "municipal_staff@example.com"


@pytest.mark.parametrize("role", [r.value for r in UserRole])
def test_every_page_opens(api, role):
    at = sign_in(role)
    from frontend.components.layout import ROLE_NAV

    for page, _, _ in ROLE_NAV[role]:
        at = press_nav(at, page)
        assert not at.error, (page, [e.value for e in at.error])
        shown = page_text(at) + " ".join(b.label for b in at.button) + " ".join(e.label for e in at.expander)
        assert not re.search("[\U0001F300-\U0001FAFF\u2600-\u27BF]", shown), page  # icons, never emojis


def test_progress_marks_the_stage_reached():
    def script():
        from frontend.components import render_timeline

        render_timeline([{"step": s, "done": s != "RESOLVED"} for s in ("SUBMITTED", "ASSIGNED", "RESOLVED")])

    shown = page_text(AppTest.from_function(script).run())
    assert re.findall(r'<li class="(\w*)">([\w ]+)', shown) == [("done", "Submitted"), ("now", "Assigned"), ("", "Resolved")]
