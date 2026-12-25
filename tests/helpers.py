"""Shared test helpers."""

import io

from PIL import Image


def make_photo(color=(120, 90, 60), size=(320, 240), fmt="JPEG", **save_options) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", size, color).save(buffer, format=fmt, **save_options)
    return buffer.getvalue()


def photo_file(**options) -> dict:
    """The camera photo that every report must have, as a form file."""
    return {"image": ("camera.jpg", make_photo(**options), "image/jpeg")}
