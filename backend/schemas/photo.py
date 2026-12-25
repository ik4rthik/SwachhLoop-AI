"""
SwachhLoop SI — Photo Link Type
==================================
Response fields of this type leave the API as signed links that expire.
"""

from typing import Annotated

from pydantic import PlainSerializer

from backend.services.photo_links import sign_photo

PhotoLink = Annotated[str | None, PlainSerializer(sign_photo, return_type=str | None)]
