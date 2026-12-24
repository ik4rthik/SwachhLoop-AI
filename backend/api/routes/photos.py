"""
SwachhLoop AI — Photo Route
==============================
Endpoint:
    GET /uploads/{name}?expires=...&signature=...  — a stored photo
"""

import time
from pathlib import PurePath

from fastapi import APIRouter, HTTPException, Response, status

from backend.services import storage_service
from backend.services.photo_links import is_valid_link
from backend.services.storage_service import REFERENCE_PREFIX

router = APIRouter()

_MEDIA_TYPES = {
    ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp",
}


@router.get(f"{REFERENCE_PREFIX}{{name}}", summary="Get a photo through its signed link")
async def get_photo(name: str, expires: int = 0, signature: str = "") -> Response:
    if not is_valid_link(name, expires, signature):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This photo link is not valid or has expired.",
        )
    media_type = _MEDIA_TYPES.get(PurePath(name).suffix.lower())
    photo = await storage_service.storage.read(name) if media_type else None
    if photo is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Photo not found.")
    return Response(photo, media_type=media_type, headers={
        "Cache-Control": f"private, max-age={max(0, expires - int(time.time()))}",
        "X-Content-Type-Options": "nosniff",
    })
