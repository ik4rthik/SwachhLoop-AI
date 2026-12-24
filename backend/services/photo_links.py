"""
SwachhLoop AI — Signed Photo Links
=====================================
Photos may show homes, vehicles or people, so a link works only for a limited
time and only if this server made it. Links are added to API responses, which
people receive only for reports they are allowed to see.
"""

import hashlib
import hmac
import time

from backend.core.config import settings
from backend.services.storage_service import REFERENCE_PREFIX

# A link works for 30 to 60 minutes. Links made in the same half hour are equal,
# so browsers and the frontend can reuse a photo they already loaded.
_PERIOD_SECONDS = 30 * 60


def _signature(name: str, expires: int) -> str:
    message = f"photo-link:{name}:{expires}".encode()
    return hmac.new(settings.secret_key.encode(), message, hashlib.sha256).hexdigest()


def sign_photo(reference: str | None) -> str | None:
    """Turn a stored reference into a link. Signing a link again renews it."""
    if not reference:
        return None
    path = reference.split("?", 1)[0]
    expires = (int(time.time()) // _PERIOD_SECONDS + 2) * _PERIOD_SECONDS
    signature = _signature(path.removeprefix(REFERENCE_PREFIX), expires)
    return f"{path}?expires={expires}&signature={signature}"


def is_valid_link(name: str, expires: int, signature: str) -> bool:
    return expires > time.time() and hmac.compare_digest(
        _signature(name, expires).encode(), signature.encode()
    )
