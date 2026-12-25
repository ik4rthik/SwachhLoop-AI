"""Deadlines, escalation and the citizen's recheck, through the API."""

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import update

from backend.models import Complaint, UserRole
from backend.repositories.user_repo import create_user, update_user_active
from backend.services.auth_service import hash_password
from backend.services.follow_up import escalate_overdue
from tests.conftest import TestSessionLocal
from tests.helpers import make_photo
from tests.test_core_loop_api import assign, auth, report, set_status


def ago(**delta) -> datetime:
    return datetime.now(timezone.utc) - timedelta(**delta)


def moment(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


async def change(complaint_id: int, **values) -> None:
    async with TestSessionLocal() as db:
        await db.execute(update(Complaint).where(Complaint.id == complaint_id).values(**values))
        await db.commit()


async def run_escalation() -> int:
    async with TestSessionLocal() as db:
        count = await escalate_overdue(db)
        await db.commit()
        return count


async def titles(client, token) -> list[str]:
    return [n["title"] for n in (await client.get("/api/notifications", headers=auth(token))).json()]


async def get(client, token, complaint_id) -> dict:
    return (await client.get(f"/api/complaints/{complaint_id}", headers=auth(token))).json()


async def recheck(client, token, complaint_id, still_there: bool, photo: bytes | None = None, note: str | None = None):
    data = {"still_there": str(still_there).lower(), **({"note": note} if note else {})}
    files = {"image": ("now.jpg", photo, "image/jpeg")} if photo else None
    return await client.post(f"/api/complaints/{complaint_id}/recheck", data=data, files=files, headers=auth(token))


async def finish_cleaning(client, cleaner, start=True) -> None:
    task_id = (await client.get("/api/tasks", headers=auth(cleaner))).json()[0]["id"]
    if start:
        await client.patch(f"/api/tasks/{task_id}", json={"status": "IN_PROGRESS"}, headers=auth(cleaner))
    await client.post(
        f"/api/tasks/{task_id}/evidence",
        files={"image": ("after.jpg", make_photo((20, 160, 60)), "image/jpeg")}, headers=auth(cleaner),
    )
    done = await client.patch(f"/api/tasks/{task_id}", json={"status": "COMPLETED"}, headers=auth(cleaner))
    assert done.status_code == 200, done.text


@pytest.fixture
async def resolved(client, citizen_token, staff_token, cleaner_token, cleaner_user) -> int:
    cid = (await report(client, citizen_token, make_photo())).json()["id"]
    await set_status(client, staff_token, cid, "VALIDATED")
    await assign(client, staff_token, cid, cleaner_user.id)
    await finish_cleaning(client, cleaner_token)
    approved = await set_status(client, staff_token, cid, "RESOLVED")
    assert approved.status_code == 200, approved.text
    return cid


class TestDeadline:
    @pytest.mark.parametrize("waste_type,hours", [(None, 12), ("Plastic Waste", 12), ("Dead Animal", 48)])
    async def test_every_report_gets_one(self, client, citizen_token, waste_type, hours):
        saved = (await report(client, citizen_token, waste_type=waste_type)).json()
        given = moment(saved["due_at"]) - datetime.now(timezone.utc)
        assert timedelta(hours=hours, minutes=-1) < given <= timedelta(hours=hours)
        assert saved["is_overdue"] is False

    async def test_missed_deadline_is_escalated_once(self, client, citizen_token, staff_token, admin_token):
        late = (await report(client, citizen_token)).json()["id"]
        on_time = (await report(client, citizen_token)).json()["id"]
        await change(late, due_at=ago(minutes=1))

        assert await run_escalation() == 1
        assert await run_escalation() == 0

        saved = await get(client, citizen_token, late)
        assert saved["is_overdue"] and saved["escalated_at"] and saved["missed_deadlines"] == 1
        assert saved["status"] == "SUBMITTED"  # its place in the process is kept
        assert (await get(client, citizen_token, on_time))["escalated_at"] is None
        assert (await titles(client, citizen_token)).count("Your Report Is Overdue") == 1
        inbox = (await client.get("/api/notifications", headers=auth(citizen_token))).json()
        assert any("WhatsApp 8078066060" in n["message"] for n in inbox)
        assert "8078066060" in [c["number"] for c in saved["higher_authorities"]]
        assert (await get(client, citizen_token, on_time))["higher_authorities"] == []
        for officer in (staff_token, admin_token):
            assert (await titles(client, officer)).count("Report Overdue") == 1
        log = (await client.get("/api/admin/audit-log", headers=auth(admin_token))).json()
        assert "ESCALATE_OVERDUE" in [entry["action"] for entry in log]

    async def test_overdue_work_can_still_be_finished(
        self, client, citizen_token, staff_token, cleaner_token, cleaner_user
    ):
        cid = (await report(client, citizen_token)).json()["id"]
        await change(cid, due_at=ago(minutes=1))
        await run_escalation()
        await set_status(client, staff_token, cid, "VALIDATED")
        await assign(client, staff_token, cid, cleaner_user.id)
        await finish_cleaning(client, cleaner_token)
        saved = (await set_status(client, staff_token, cid, "RESOLVED")).json()
        assert saved["status"] == "RESOLVED" and saved["is_overdue"] is False
        assert saved["missed_deadlines"] == 1  # stays on record

    async def test_resolved_and_old_reports_are_left_alone(self, client, citizen_token, resolved):
        old = (await report(client, citizen_token)).json()["id"]
        await change(old, due_at=None)
        await change(resolved, due_at=ago(days=1))
        assert await run_escalation() == 0
        assert (await get(client, citizen_token, old))["is_overdue"] is False

    async def test_attention_list_and_overdue_count(self, client, citizen_token, staff_token, resolved):
        await change(resolved, due_at=ago(days=3))
        ids = [(await report(client, citizen_token)).json()["id"] for _ in range(4)]
        await change(ids[0], due_at=ago(minutes=5))
        await change(ids[1], due_at=ago(hours=5))
        await set_status(client, staff_token, ids[2], "ESCALATED")

        listed = await client.get("/api/complaints?needs_attention=true", headers=auth(staff_token))
        assert [c["id"] for c in listed.json()] == [ids[1], ids[0], ids[2]]
        stats = (await client.get("/api/stats/municipal", headers=auth(staff_token))).json()
        assert stats["overdue"] == 2

    async def test_attention_filter_never_shows_a_citizen_other_reports(self, client, citizen_token, staff_token):
        other = (await report(client, staff_token)).json()["id"]
        await change(other, due_at=ago(minutes=5))
        listed = await client.get("/api/complaints?needs_attention=true", headers=auth(citizen_token))
        assert listed.json() == []


class TestRecheck:
    async def test_no_answer_leaves_the_report_resolved(self, client, citizen_token, resolved):
        await change(resolved, resolved_at=ago(days=30), due_at=ago(days=30))
        assert await run_escalation() == 0
        saved = await get(client, citizen_token, resolved)
        assert saved["status"] == "RESOLVED" and saved["reopened_count"] == 0 and not saved["is_overdue"]

    async def test_confirming_closes_the_report(self, client, citizen_token, resolved):
        assert (await get(client, citizen_token, resolved))["can_recheck"] is True
        answer = await recheck(client, citizen_token, resolved, still_there=False)
        assert answer.status_code == 200, answer.text
        saved = answer.json()
        assert saved["status"] == "RESOLVED" and saved["citizen_confirmed_at"] and not saved["can_recheck"]
        again = await recheck(client, citizen_token, resolved, still_there=True, photo=make_photo())
        assert again.status_code == 409

    async def test_still_there_reopens_and_keeps_the_evidence(
        self, client, citizen_token, staff_token, admin_token, cleaner_token, resolved
    ):
        approved_photo = (await get(client, citizen_token, resolved))["after_image_url"].split("?")[0]
        await change(resolved, due_at=ago(hours=1), escalated_at=ago(hours=1), missed_deadlines=1)

        answer = await recheck(client, citizen_token, resolved, True, make_photo((90, 40, 10)), " Bags remain ")
        assert answer.status_code == 200, answer.text
        saved = answer.json()
        assert (saved["status"], saved["reopened_count"], saved["missed_deadlines"]) == ("CLEANING", 1, 1)
        assert moment(saved["due_at"]) > datetime.now(timezone.utc) and saved["escalated_at"] is None
        assert saved["after_image_url"] is None and saved["resolved_at"] is None

        check = saved["rechecks"][0]
        assert check["still_there"] and check["note"] == "Bags remain" and check["approved_at"]
        assert check["after_image_url"].split("?")[0] == approved_photo
        for url in (check["image_url"], check["after_image_url"]):
            assert (await client.get(url)).status_code == 200

        for officer in (staff_token, admin_token):
            assert "Citizen Says Waste Is Still There" in await titles(client, officer)
        assert "Cleanup Needs More Work" in await titles(client, cleaner_token)

        # The old approval cannot be reused; new work can be approved and checked again
        assert (await set_status(client, staff_token, resolved, "RESOLVED")).status_code == 409
        await finish_cleaning(client, cleaner_token, start=False)
        assert (await set_status(client, staff_token, resolved, "RESOLVED")).json()["can_recheck"] is True

    async def test_a_reopened_report_can_be_late_again(self, client, citizen_token, resolved):
        await change(resolved, missed_deadlines=1, escalated_at=ago(hours=1))
        await recheck(client, citizen_token, resolved, True, make_photo())
        await change(resolved, due_at=ago(minutes=1))
        assert await run_escalation() == 1
        assert (await get(client, citizen_token, resolved))["missed_deadlines"] == 2

    async def test_inactive_cleaner_is_not_given_the_work(self, client, citizen_token, cleaner_user, resolved):
        async with TestSessionLocal() as db:
            await update_user_active(db, cleaner_user.id, False)
            await db.commit()
        saved = (await recheck(client, citizen_token, resolved, True, make_photo())).json()
        assert saved["status"] == "VALIDATED" and saved["can_assign"]

    async def test_still_there_needs_a_real_photo(self, client, citizen_token, resolved):
        assert (await recheck(client, citizen_token, resolved, True)).status_code == 422
        assert (await recheck(client, citizen_token, resolved, True, b"not a photo")).status_code == 422
        assert (await get(client, citizen_token, resolved))["status"] == "RESOLVED"

    async def test_only_the_reporter_can_answer(
        self, client, db_session, staff_token, cleaner_token, admin_token, resolved
    ):
        await create_user(db_session, "other@example.com", hash_password("testpass123"), "Other", UserRole.CITIZEN)
        await db_session.commit()
        login = await client.post("/api/auth/login", json={"email": "other@example.com", "password": "testpass123"})
        for token in (login.json()["access_token"], staff_token, cleaner_token, admin_token):
            assert (await recheck(client, token, resolved, still_there=False)).status_code == 403
        assert (await client.post(f"/api/complaints/{resolved}/recheck", data={"still_there": "true"})).status_code == 401

    async def test_only_after_approval_and_within_the_window(self, client, citizen_token, resolved):
        open_report = (await report(client, citizen_token)).json()["id"]
        assert (await recheck(client, citizen_token, open_report, False)).status_code == 409
        await change(resolved, resolved_at=ago(days=7, minutes=1))
        assert (await get(client, citizen_token, resolved))["can_recheck"] is False
        assert (await recheck(client, citizen_token, resolved, True, make_photo())).status_code == 409

    async def test_staff_escalating_a_resolved_report_restarts_its_deadline(
        self, client, citizen_token, staff_token, resolved
    ):
        await change(resolved, due_at=ago(days=2))
        saved = (await set_status(client, staff_token, resolved, "ESCALATED")).json()
        assert saved["is_overdue"] is False and saved["resolved_at"] is None
        assert await run_escalation() == 0
