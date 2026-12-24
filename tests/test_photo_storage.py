"""Private photos: signed links and the Supabase Storage backend."""

import json
import logging

import httpx
import pytest
from sqlalchemy import func, select

from backend.models import Complaint
from backend.services import photo_links, storage_service
from backend.services.photo_links import sign_photo
from backend.services.storage_service import StorageError, SupabaseStorageBackend
from tests.helpers import make_photo

NEW_KEY = "sb_secret_test"


class FakeSupabase:
    """Answers like Supabase Storage's HTTP API, keeping files in memory."""

    def __init__(self, buckets=()):
        self.buckets = {b["id"]: b for b in buckets}
        self.files: dict[str, bytes] = {}
        self.requests: list[httpx.Request] = []
        self.outage: Exception | int | None = None

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if isinstance(self.outage, Exception):
            raise self.outage
        if self.outage:
            return httpx.Response(self.outage)
        if request.headers.get("apikey") != NEW_KEY:
            return httpx.Response(403, json={"statusCode": "403", "message": "Invalid key"})
        path = request.url.path.removeprefix("/storage/v1")
        if path == "/bucket" and request.method == "GET":
            return httpx.Response(200, json=list(self.buckets.values()))
        if path == "/bucket":
            bucket = json.loads(request.content)
            self.buckets[bucket["id"]] = bucket
            return httpx.Response(200, json={"name": bucket["id"]})
        if request.method == "POST":
            self.files[path] = request.content
            return httpx.Response(200, json={"Key": path})
        if path in self.files:
            return httpx.Response(200, content=self.files[path])
        return httpx.Response(400, json={"statusCode": "404", "error": "not_found"})

    def backend(self, key=NEW_KEY) -> SupabaseStorageBackend:
        return SupabaseStorageBackend(
            "https://demo.supabase.co/", key, "waste-photos", transport=httpx.MockTransport(self)
        )


@pytest.fixture
def supabase(monkeypatch) -> FakeSupabase:
    """The app, storing its photos in a fake Supabase project."""
    fake = FakeSupabase()
    monkeypatch.setattr(storage_service, "storage", fake.backend())
    return fake


async def report(client, token):
    return await client.post(
        "/api/complaints",
        data={"description": "Rubbish beside the road", "location_label": "Kalady Junction"},
        files={"image": ("waste.jpg", make_photo(), "image/jpeg")},
        headers={"Authorization": f"Bearer {token}"},
    )


# --- Signed links -----------------------------------------------------------

async def test_photo_opens_only_through_its_own_signed_link(client, citizen_token):
    first = (await report(client, citizen_token)).json()["image_url"]
    second = (await report(client, citizen_token)).json()["image_url"]
    path, query = first.split("?")
    assert (await client.get(first)).status_code == 200
    for bad in (path, first[:-1], f"{second.split('?')[0]}?{query}", f"{path}?expires=9999999999&signature=x"):
        assert (await client.get(bad)).status_code == 403, bad


async def test_link_expires_within_the_hour(client, citizen_token, monkeypatch):
    link = (await report(client, citizen_token)).json()["image_url"]
    now = photo_links.time.time()
    monkeypatch.setattr(photo_links.time, "time", lambda: now + 29 * 60)
    assert (await client.get(link)).status_code == 200
    monkeypatch.setattr(photo_links.time, "time", lambda: now + 61 * 60)
    assert (await client.get(link)).status_code == 403


async def test_database_keeps_the_plain_reference(client, citizen_token, db_session):
    link = (await report(client, citizen_token)).json()["image_url"]
    assert await db_session.scalar(select(Complaint.image_url)) == link.split("?")[0]


def test_signing_twice_gives_one_signature():
    link = sign_photo("/uploads/a.jpg")
    assert sign_photo(link) == link
    assert sign_photo(None) is None


# --- Supabase ---------------------------------------------------------------

async def test_report_photo_goes_to_supabase_and_back(client, citizen_token, supabase):
    link = (await report(client, citizen_token)).json()["image_url"]
    name = link.split("?")[0].removeprefix("/uploads/")
    assert list(supabase.files) == [f"/object/waste-photos/{name}"]
    assert supabase.requests[0].headers["content-type"] == "image/jpeg"

    photo = await client.get(link)
    assert photo.status_code == 200
    assert photo.content == supabase.files[f"/object/waste-photos/{name}"]


async def test_missing_photo_is_404(client, supabase):
    assert (await client.get(sign_photo("/uploads/gone.jpg"))).status_code == 404


@pytest.mark.parametrize("outage", [httpx.ConnectError("down"), httpx.ReadTimeout("slow"), 500, 403])
async def test_outage_is_reported_and_saves_no_half_report(
    client, citizen_token, supabase, db_session, outage
):
    supabase.outage = outage
    response = await report(client, citizen_token)
    assert response.status_code == 503
    assert "Photo storage is not available" in response.json()["detail"]
    assert await db_session.scalar(select(func.count(Complaint.id))) == 0


async def test_first_start_creates_a_private_bucket():
    fake = FakeSupabase()
    await fake.backend().prepare()
    assert fake.buckets["waste-photos"]["public"] is False
    await fake.backend().prepare()
    assert [r.method for r in fake.requests] == ["GET", "POST", "GET"]


async def test_start_refuses_a_public_bucket_or_wrong_key():
    fake = FakeSupabase([{"id": "waste-photos", "public": True}])
    with pytest.raises(RuntimeError, match="is public"):
        await fake.backend().prepare()
    with pytest.raises(RuntimeError, match="SUPABASE_SECRET_KEY"):
        await fake.backend("sb_secret_wrong").prepare()


async def test_start_continues_when_supabase_is_down(caplog):
    fake = FakeSupabase()
    fake.outage = httpx.ConnectError("down")
    with caplog.at_level(logging.ERROR):
        await fake.backend().prepare()
    assert "Photo storage check failed" in caplog.text


async def test_key_is_sent_the_way_each_kind_needs():
    fake = FakeSupabase()
    await fake.backend().read("a.jpg")
    with pytest.raises(StorageError):
        await fake.backend("eyJold.service.role").read("a.jpg")
    new, old = fake.requests
    assert new.headers["apikey"] == NEW_KEY and "authorization" not in new.headers
    assert old.headers["authorization"] == "Bearer eyJold.service.role"
