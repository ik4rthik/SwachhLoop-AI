"""
SwachhLoop SI — Photo Storage
================================
Where photos are kept, chosen with STORAGE_BACKEND:
  local     this server's disk (development)
  supabase  a private Supabase Storage bucket

The database stores a photo's reference ("/uploads/<name>"), which is the same
for every backend and opens nothing by itself. The API hands out signed links
made from it (services/photo_links.py), and only the backend reads the storage.
"""

import logging
import uuid
from abc import ABC, abstractmethod
from pathlib import Path

import httpx

from backend.core.config import Settings, settings

logger = logging.getLogger(__name__)

REFERENCE_PREFIX = "/uploads/"


class StorageError(Exception):
    """The photo storage could not be reached or refused the request."""


class StorageBackend(ABC):
    """Interface for photo storage providers. Names are made by save_upload()."""

    async def prepare(self) -> None:
        """Check the storage at startup. Raise RuntimeError if it is misconfigured."""

    @abstractmethod
    async def save(self, name: str, data: bytes, content_type: str) -> None:
        """Store a new photo."""

    @abstractmethod
    async def read(self, name: str) -> bytes | None:
        """Return a photo, or None when there is no such photo."""


class LocalStorageBackend(StorageBackend):
    """Files on this server's disk. Hosts such as Render erase them on restart."""

    def __init__(self, upload_dir: str) -> None:
        self._dir = Path(upload_dir)
        self._dir.mkdir(parents=True, exist_ok=True)

    async def save(self, name: str, data: bytes, content_type: str) -> None:
        (self._dir / name).write_bytes(data)

    async def read(self, name: str) -> bytes | None:
        path = self._dir / name
        return path.read_bytes() if path.is_file() else None


class SupabaseStorageBackend(StorageBackend):
    """A private Supabase Storage bucket, created on first start."""

    def __init__(
        self, url: str, secret_key: str, bucket: str,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._base_url = f"{url.rstrip('/')}/storage/v1"
        self._bucket = bucket
        self._transport = transport
        self._headers = {"apikey": secret_key}
        if secret_key.startswith("eyJ"):  # the older service_role key is a JWT
            self._headers["Authorization"] = f"Bearer {secret_key}"

    async def _request(self, method: str, path: str, **kwargs) -> httpx.Response:
        try:
            async with httpx.AsyncClient(
                headers=self._headers, timeout=20, transport=self._transport
            ) as client:
                response = await client.request(method, f"{self._base_url}{path}", **kwargs)
        except httpx.HTTPError as err:
            raise StorageError(f"Supabase Storage is unreachable ({type(err).__name__})") from err
        if response.status_code >= 500:
            raise StorageError(f"Supabase Storage failed with status {response.status_code}")
        return response

    async def prepare(self) -> None:
        try:
            response = await self._request("GET", "/bucket")
            if response.is_error:
                raise RuntimeError(
                    f"Supabase Storage refused the request (status {response.status_code}). "
                    "Check SUPABASE_URL and SUPABASE_SECRET_KEY."
                )
            bucket = next((b for b in response.json() if b["id"] == self._bucket), None)
            if bucket is None:
                await self._create_bucket()
            elif bucket["public"]:
                raise RuntimeError(
                    f"The Supabase bucket '{self._bucket}' is public, so anyone could open "
                    "the photos. Make it private in the Supabase dashboard."
                )
        except StorageError as err:
            # Probably temporary: the rest of the app still works without photos.
            logger.error("Photo storage check failed: %s", err)

    async def _create_bucket(self) -> None:
        response = await self._request("POST", "/bucket", json={
            "id": self._bucket,
            "name": self._bucket,
            "public": False,
            "allowed_mime_types": ["image/jpeg"],
        })
        if response.is_error and response.status_code != 409:
            raise RuntimeError(
                f"The Supabase bucket '{self._bucket}' could not be created "
                f"(status {response.status_code})."
            )
        logger.info("Private photo bucket '%s' created.", self._bucket)

    async def save(self, name: str, data: bytes, content_type: str) -> None:
        response = await self._request(
            "POST", f"/object/{self._bucket}/{name}",
            content=data, headers={"Content-Type": content_type},
        )
        if response.is_error:
            raise StorageError(f"Supabase Storage refused a photo (status {response.status_code})")

    async def read(self, name: str) -> bytes | None:
        response = await self._request("GET", f"/object/{self._bucket}/{name}")
        if response.is_success:
            return response.content
        if response.status_code == 404 or _reported_status(response) == "404":
            return None
        raise StorageError(f"Supabase Storage refused to return a photo (status {response.status_code})")


def _reported_status(response: httpx.Response) -> str | None:
    """Supabase may answer 400 and give the real status in the body."""
    try:
        return str(response.json().get("statusCode"))
    except (ValueError, AttributeError):
        return None


def create_storage(config: Settings) -> StorageBackend:
    if config.storage_backend == "supabase":
        return SupabaseStorageBackend(
            config.supabase_url, config.supabase_secret_key, config.supabase_bucket
        )
    return LocalStorageBackend(config.upload_dir)


storage = create_storage(settings)


async def save_upload(data: bytes, extension: str, content_type: str) -> str:
    """Store a file under a new random name and return its reference."""
    name = f"{uuid.uuid4().hex}{extension}"
    await storage.save(name, data, content_type)
    return f"{REFERENCE_PREFIX}{name}"
