"""Report -> clean -> verify rules, enforced by the API."""

import io

import pytest
from httpx import AsyncClient
from PIL import Image

from tests.helpers import make_photo


def auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


async def report(client: AsyncClient, token: str, photo: bytes | None = make_photo(), **fields):
    data = {"description": "Rubbish beside the road", "location_label": "Kalady Junction", **fields}
    data = {k: v for k, v in data.items() if v is not None}
    files = {"image": ("waste.jpg", photo, "image/jpeg")} if photo is not None else None
    return await client.post("/api/complaints", data=data, files=files, headers=auth(token))


async def set_status(client, token, complaint_id, status):
    return await client.patch(
        f"/api/complaints/{complaint_id}/status", json={"status": status}, headers=auth(token)
    )


async def assign(client, token, complaint_id, cleaner_id):
    return await client.patch(
        f"/api/complaints/{complaint_id}/assign", json={"cleaner_id": cleaner_id}, headers=auth(token)
    )


class TestReport:
    async def test_photo_and_place_are_saved(self, client, citizen_token):
        resp = await report(client, citizen_token, make_photo(), latitude="10.1667", longitude="76.4333")
        assert resp.status_code == 201, resp.text
        saved = resp.json()
        assert saved["location_label"] == "Kalady Junction"
        assert (saved["latitude"], saved["longitude"]) == (10.1667, 76.4333)
        assert saved["title"] == "Rubbish beside the road"

        photo = await client.get(saved["image_url"])
        assert photo.status_code == 200
        assert photo.headers["content-type"] == "image/jpeg"
        assert photo.headers["x-content-type-options"] == "nosniff"

    @pytest.mark.parametrize("fields", [
        {"location_label": None},
        {"description": None},
        {"location_label": "   "},
        {"latitude": "10.1"},
        {"latitude": "95", "longitude": "76"},
        {"latitude": "nan", "longitude": "76"},
        {"location_label": "x" * 301},
    ])
    async def test_unusable_report_is_rejected(self, client, citizen_token, fields):
        assert (await report(client, citizen_token, **fields)).status_code == 422

    async def test_report_without_a_camera_photo_is_rejected(self, client, citizen_token):
        missing = await report(client, citizen_token, None)
        assert missing.status_code == 422 and "with the camera" in missing.json()["detail"]
        # A photo from the device does not replace the camera photo
        only_extra = await client.post(
            "/api/complaints", data={"description": "Rubbish", "location_label": "Kalady"},
            files={"extra_image": ("old.jpg", make_photo(), "image/jpeg")}, headers=auth(citizen_token),
        )
        assert only_extra.status_code == 422
        assert (await client.get("/api/complaints", headers=auth(citizen_token))).json() == []

    async def test_device_photo_is_kept_apart_from_the_camera_photo(self, client, citizen_token):
        async def send(extra: bytes):
            return await client.post(
                "/api/complaints", data={"description": "Rubbish", "latitude": "10.17", "longitude": "76.44"},
                files={"image": ("camera.jpg", make_photo(size=(64, 48)), "image/jpeg"), "extra_image": ("old.jpg", extra, "image/jpeg")},
                headers=auth(citizen_token),
            )

        saved = (await send(make_photo(size=(30, 20)))).json()
        for field, size in (("image_url", (64, 48)), ("extra_image_url", (30, 20))):
            assert Image.open(io.BytesIO((await client.get(saved[field])).content)).size == size
        assert (await send(b"not a photo")).status_code == 422

    @pytest.mark.parametrize("data", [
        b"<script>alert(1)</script>", b"", make_photo()[:400], make_photo(fmt="GIF"),
    ])
    async def test_non_photo_is_rejected(self, client, citizen_token, data):
        assert (await report(client, citizen_token, data)).status_code == 422

    async def test_photo_metadata_is_removed(self, client, citizen_token):
        exif = Image.Exif()
        exif[0x010F] = "PrivatePhoneMaker"
        original = make_photo(exif=exif)
        assert b"PrivatePhoneMaker" in original
        saved = (await report(client, citizen_token, original)).json()
        assert b"PrivatePhoneMaker" not in (await client.get(saved["image_url"])).content

    async def test_large_photo_is_reduced(self, client, citizen_token):
        saved = (await report(client, citizen_token, make_photo(size=(4000, 3000)))).json()
        stored = (await client.get(saved["image_url"])).content
        assert Image.open(io.BytesIO(stored)).size == (1600, 1200)

    async def test_no_ai_result_is_claimed_without_a_model(self, client, citizen_token):
        saved = (await report(client, citizen_token, make_photo())).json()
        assert saved["waste_type"] is None
        assert saved["waste_confidence"] is None

    async def test_suggestions_never_replace_the_reporters_choice(self, client, citizen_token):
        text = "Hospital syringes dumped here"
        suggested = (await report(client, citizen_token, description=text)).json()
        assert (suggested["waste_type"], suggested["priority"]) == ("biohazard", "CRITICAL")
        chosen = (await report(client, citizen_token, description=text, waste_type="Other", priority="LOW")).json()
        assert (chosen["waste_type"], chosen["priority"]) == ("Other", "LOW")


class TestLoop:
    async def _in_verification(self, client, citizen, staff, cleaner, cleaner_id) -> tuple[int, int]:
        cid = (await report(client, citizen, make_photo())).json()["id"]
        assert (await set_status(client, staff, cid, "VALIDATED")).status_code == 200
        assert (await assign(client, staff, cid, cleaner_id)).status_code == 200
        tid = (await client.get("/api/tasks", headers=auth(cleaner))).json()[0]["id"]
        await client.patch(f"/api/tasks/{tid}", json={"status": "IN_PROGRESS"}, headers=auth(cleaner))
        up = await client.post(
            f"/api/tasks/{tid}/evidence",
            files={
                "image": ("after.png", make_photo((20, 160, 60), fmt="PNG"), "image/png"),
                "extra_image": ("more.jpg", make_photo(), "image/jpeg"),
            },
            headers=auth(cleaner),
        )
        assert up.status_code == 200, up.text
        done = await client.patch(f"/api/tasks/{tid}", json={"status": "COMPLETED"}, headers=auth(cleaner))
        assert done.status_code == 200, done.text
        assert done.json()["before_image_url"] and done.json()["after_image_url"] and done.json()["after_extra_image_url"]
        return cid, tid

    async def test_verified_cleanup_resolves_and_notifies(
        self, client, citizen_token, staff_token, cleaner_token, cleaner_user
    ):
        cid, _ = await self._in_verification(client, citizen_token, staff_token, cleaner_token, cleaner_user.id)
        resolved = await set_status(client, staff_token, cid, "RESOLVED")
        assert resolved.status_code == 200, resolved.text

        mine = (await client.get(f"/api/complaints/{cid}", headers=auth(citizen_token))).json()
        assert mine["status"] == "RESOLVED" and mine["after_image_url"] and mine["completed_at"]
        notes = (await client.get("/api/notifications", headers=auth(citizen_token))).json()
        assert "Complaint Resolved" in [n["title"] for n in notes]
        stats = (await client.get("/api/stats/municipal", headers=auth(staff_token))).json()
        assert stats["avg_resolution_hours"] is not None

    async def test_rework_needs_a_new_photo(
        self, client, citizen_token, staff_token, cleaner_token, cleaner_user
    ):
        cid, tid = await self._in_verification(client, citizen_token, staff_token, cleaner_token, cleaner_user.id)
        back = await set_status(client, staff_token, cid, "CLEANING")
        assert back.status_code == 200, back.text
        assert back.json()["after_image_url"] is None and back.json()["after_extra_image_url"] is None
        assert "RESOLVED" not in back.json()["next_statuses"]
        again = await client.patch(f"/api/tasks/{tid}", json={"status": "COMPLETED"}, headers=auth(cleaner_token))
        assert again.status_code == 409

    @pytest.mark.parametrize("target", ["RESOLVED", "ASSIGNED", "CLEANING", "VERIFICATION"])
    async def test_steps_cannot_be_skipped(self, client, citizen_token, staff_token, target):
        cid = (await report(client, citizen_token)).json()["id"]
        assert (await set_status(client, staff_token, cid, target)).status_code == 409

    async def test_escalation_does_not_bypass_verification(self, client, citizen_token, staff_token):
        cid = (await report(client, citizen_token)).json()["id"]
        escalated = (await set_status(client, staff_token, cid, "ESCALATED")).json()
        assert "RESOLVED" not in escalated["next_statuses"]
        assert (await set_status(client, staff_token, cid, "RESOLVED")).status_code == 409

    async def test_finished_work_cannot_be_reassigned_or_changed(
        self, client, citizen_token, staff_token, cleaner_token, cleaner_user
    ):
        cid, tid = await self._in_verification(client, citizen_token, staff_token, cleaner_token, cleaner_user.id)
        assert (await assign(client, staff_token, cid, cleaner_user.id)).status_code == 409
        restart = await client.patch(f"/api/tasks/{tid}", json={"status": "IN_PROGRESS"}, headers=auth(cleaner_token))
        assert restart.status_code == 409
        swap = await client.post(
            f"/api/tasks/{tid}/evidence",
            files={"image": ("x.jpg", make_photo(), "image/jpeg")}, headers=auth(cleaner_token),
        )
        assert swap.status_code == 409
