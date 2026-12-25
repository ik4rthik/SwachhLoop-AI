"""
SwachhLoop SI — Evidence Image Intake
=======================================
Every uploaded photo passes through here before it is stored.

The picture is decoded and written again as a fresh JPEG, so only real images
are kept, a disguised file cannot be served back to a browser, and hidden
metadata (such as the GPS position in a phone photo) is not published.
"""

import asyncio
import io

from fastapi import HTTPException, UploadFile, status
from PIL import Image, ImageOps

from backend.core.config import settings
from backend.core.guardrails import validate_image_bytes
from backend.services.storage_service import save_upload

ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}
MAX_STORED_DIMENSION = 1600


class InvalidImageError(ValueError):
    """The upload is not a photo that can be used as evidence."""


def normalise_image(data: bytes) -> bytes:
    """Return the photo as a clean, upright, size-limited JPEG."""
    check = validate_image_bytes(data)
    if not check.is_valid:
        raise InvalidImageError("The photo is empty, damaged or not an image.")
    if check.sanitized_content["format"] not in ALLOWED_FORMATS:
        raise InvalidImageError("Use a JPEG, PNG or WebP photo.")
    try:
        with Image.open(io.BytesIO(data)) as source:
            image = ImageOps.exif_transpose(source).convert("RGB")
        image.thumbnail((MAX_STORED_DIMENSION, MAX_STORED_DIMENSION))
        output = io.BytesIO()
        image.save(output, format="JPEG", quality=82)
    except (OSError, ValueError, SyntaxError) as err:
        raise InvalidImageError("The photo is damaged and could not be read.") from err
    return output.getvalue()


def was_sent(upload: UploadFile | None) -> bool:
    return upload is not None and bool(upload.filename)


async def store_photos(live: UploadFile, extra: UploadFile | None = None) -> tuple[str, str | None, bytes]:
    """
    Store the camera photo and, if there is one, the photo added from the device.

    Both are checked before either is stored. Returns their references and the
    clean bytes of the camera photo.
    """
    photo = await _clean(live)
    extra_photo = await _clean(extra) if was_sent(extra) else None
    reference = await save_upload(photo, ".jpg", "image/jpeg")
    extra_reference = await save_upload(extra_photo, ".jpg", "image/jpeg") if extra_photo else None
    return reference, extra_reference, photo


async def _clean(upload: UploadFile) -> bytes:
    limit = settings.max_image_upload_bytes
    data = await upload.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Image must be smaller than {limit // (1024 * 1024)} MB.",
        )
    try:
        return await asyncio.to_thread(normalise_image, data)
    except InvalidImageError as err:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(err)
        ) from err
