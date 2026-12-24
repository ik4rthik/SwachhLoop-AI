"""
Drives the real Streamlit screens against the real API.

The browser's part is played by Streamlit's AppTest; only the file picker is
replaced, because AppTest cannot choose a file.
"""

import asyncio
import io
import re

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
    chosen = {"photo": None}
    monkeypatch.setattr(st, "file_uploader", lambda *a, **k: chosen["photo"])

    def pick(color):
        chosen["photo"] = PickedFile(make_photo(color)) if color else None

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
    next(b for b in at.button if b.label.startswith("Sign In")).click()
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
    citizen = press(sign_in("citizen"), "Report Waste")
    pick_photo((150, 80, 40))
    fill_report(citizen)
    citizen = press(citizen, "Submit Report")
    assert "Report Submitted Successfully" in page_text(citizen)
    assert "Attached" in page_text(citizen)

    # Staff see the escaped text, then validate and assign
    staff = press(press(sign_in("municipal_staff"), "Complaints"), "View")
    assert "Kalady Junction" in page_text(staff)
    assert "&lt;b&gt;by the drain" in page_text(staff)
    assert "<b>by the drain" not in page_text(staff)
    assert not [b for b in staff.button if "Approve" in b.label]
    staff = press(press(staff, "Validate report"), "👷 Assign")
    assert "Test cleaner" in page_text(staff)

    # Cleaner starts, cannot finish without a photo, then finishes with one
    cleaner = press(press(sign_in("cleaner"), "My Tasks"), "View Task")
    cleaner = press(cleaner, "Start Cleaning")
    pick_photo(None)
    press(cleaner, "Submit for Verification", stay=True)
    assert any("upload an after photo" in w.value for w in cleaner.warning)
    pick_photo((30, 170, 60))
    cleaner = press(cleaner, "Submit for Verification")
    assert "Task Submitted for Verification" in page_text(cleaner)

    # Staff approve; the citizen sees the result
    press(next_screen(staff), "Approve cleanup")
    citizen = press(press(sign_in("citizen"), "My Complaints"), "View Details")
    assert "Cleanup Verified" in page_text(citizen)

    token = api.post("/api/auth/login", json={"email": "citizen@example.com", "password": PASSWORD}).json()["access_token"]
    saved = api.get("/api/complaints", headers={"Authorization": f"Bearer {token}"}).json()[0]
    assert saved["status"] == "RESOLVED"
    assert (saved["latitude"], saved["longitude"]) == (10.17, 76.44)
    assert saved["image_url"] and saved["after_image_url"]


def test_failed_report_is_not_shown_as_success(api, pick_photo, monkeypatch):
    citizen = press(sign_in("citizen"), "Report Waste")
    fill_report(citizen)

    def offline(*args, **kwargs):
        raise httpx.ConnectError("offline")

    monkeypatch.setattr(httpx, "request", offline)
    press(citizen, "Submit Report", stay=True)
    assert any("was not submitted" in e.value for e in citizen.error)
    assert "Submitted Successfully" not in page_text(citizen)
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
    press(at, "Sign In", stay=True)
    assert [e.value for e in at.error] == ["Invalid email or password."]

    next(t for t in at.text_input if t.label == "Full name").input("New Person")
    at.text_input(key="register_email").input("new@example.com")
    at.text_input(key="register_password").input("long-enough")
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
