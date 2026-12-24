"""Secrets, demo accounts, login limits and stored files."""

from pathlib import Path

import pytest
from pydantic import ValidationError
from sqlalchemy import select

from backend.core.config import Settings, settings
from backend.db import init_db
from backend.models.user import User, UserRole
from backend.repositories.user_repo import create_user
from backend.services.auth_service import hash_password, verify_password
from backend.services.login_limiter import LoginLimiter
from backend.services.photo_links import sign_photo

GOOD_KEY = "k" * 40


@pytest.mark.parametrize("key", ["", "short", "CHANGE_ME_generate_a_secure_random_key_32_chars"])
def test_production_refuses_a_weak_secret(key):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, app_env="production", secret_key=key)


def test_development_never_uses_the_published_secret():
    placeholder = "CHANGE_ME_generate_a_secure_random_key_32_chars"
    first = Settings(_env_file=None, app_env="development", secret_key=placeholder)
    second = Settings(_env_file=None, app_env="development", secret_key=placeholder)
    assert placeholder != first.secret_key != second.secret_key


def test_production_refuses_the_public_demo_password():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, app_env="production", secret_key=GOOD_KEY, seed_demo_users=True)
    Settings(
        _env_file=None, app_env="production", secret_key=GOOD_KEY,
        seed_demo_users=True, demo_user_password="a-private-password",
    )


def test_demo_accounts_are_off_by_default():
    assert Settings.model_fields["seed_demo_users"].default is False


async def test_leftover_demo_admin_cannot_sign_in(client, db_session, monkeypatch):
    await create_user(
        db_session, "admin@swachhloop.ai", hash_password("demo123"), "Old Demo Admin", UserRole.ADMIN
    )
    await db_session.commit()
    login = {"email": "Admin@swachhloop.ai", "password": "demo123"}
    assert (await client.post("/api/auth/login", json=login)).status_code == 401
    monkeypatch.setattr(settings, "seed_demo_users", True)
    assert (await client.post("/api/auth/login", json=login)).status_code == 200


async def test_bootstrap_admin_is_created_once(db_session, monkeypatch):
    monkeypatch.setattr(settings, "bootstrap_admin_email", "Boss@example.com")
    monkeypatch.setattr(settings, "bootstrap_admin_password", "first-password")
    await init_db.bootstrap_admin(db_session)
    monkeypatch.setattr(settings, "bootstrap_admin_password", "second-password")
    await init_db.bootstrap_admin(db_session)
    users = (await db_session.execute(select(User))).scalars().all()
    assert [(u.email, u.role) for u in users] == [("boss@example.com", UserRole.ADMIN)]
    assert verify_password("first-password", users[0].hashed_password)


async def test_repeated_wrong_passwords_are_blocked(client, citizen_user):
    def attempt(email, password):
        return client.post("/api/auth/login", json={"email": email, "password": password})

    for _ in range(settings.login_max_failures):
        assert (await attempt(citizen_user.email, "wrong")).status_code == 401
    blocked = await attempt(citizen_user.email, "testpass123")
    assert blocked.status_code == 429
    assert int(blocked.headers["retry-after"]) > 0
    assert (await attempt("someone.else@example.com", "wrong")).status_code == 401


async def test_new_account_is_not_blocked_by_earlier_wrong_tries(client):
    login = {"email": "New.Person@example.com", "password": "right-password"}
    for _ in range(settings.login_max_failures):
        await client.post("/api/auth/login", json={**login, "password": "wrong"})
    blocked = await client.post("/api/auth/login", json=login)
    assert blocked.status_code == 429
    assert blocked.json()["detail"] == "Too many failed sign-in attempts. Try again in 5 minutes."

    created = await client.post("/api/auth/register", json={**login, "full_name": "New Person"})
    assert created.status_code == 201, created.text
    assert (await client.post("/api/auth/login", json=login)).status_code == 200


def test_login_limit_expires(monkeypatch):
    now = [1000.0]
    monkeypatch.setattr("backend.services.login_limiter.time.monotonic", lambda: now[0])
    limiter = LoginLimiter(max_failures=2, window_seconds=60)
    limiter.record_failure("a")
    limiter.record_failure("a")
    assert limiter.retry_after("a") == 60
    now[0] += 61
    assert limiter.retry_after("a") == 0


async def test_only_photos_are_served_from_uploads(client):
    page = Path(settings.upload_dir) / "old-upload.html"
    page.write_text("<script>alert(1)</script>")
    assert (await client.get(sign_photo("/uploads/old-upload.html"))).status_code == 404
