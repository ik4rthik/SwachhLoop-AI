"""
SwachhLoop SI — Live Photo and Current Location
==================================================
Streamlit has no button for the back camera of a phone or for GPS, so both are a
small page of our own (device/index.html) that Streamlit shows inside the form.

A photo can only come from the camera here; there is no file picker. Someone who
knows how to call the API directly can still send any picture, so staff should
keep comparing the photos themselves.
"""

import base64
import binascii
from dataclasses import dataclass
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

# A laptop without GPS may only know the town. That would put a report in the wrong street.
MAX_ACCURACY_METRES = 500
PHOTO_TYPES = ["jpg", "jpeg", "png", "webp"]

_device = components.declare_component("swachhloop_device", path=str(Path(__file__).parent / "device"))


@dataclass(frozen=True)
class LivePhoto:
    """A camera photo, with the same interface as a Streamlit upload."""
    id: str
    data: bytes
    name: str = "camera.jpg"
    type: str = "image/jpeg"

    def getvalue(self) -> bytes:
        return self.data


def live_photo(label: str, key: str) -> LivePhoto | None:
    """The photo taken with the camera, or None until there is one."""
    kept = f"{key}_kept"
    _keep(st.session_state.get(key), kept)
    photo = st.session_state.get(kept)
    value = _device(kind="camera", label=label, saved=photo.id if photo else None, height=190, key=key)
    _keep(value, kept)
    photo = st.session_state.get(kept)
    # The browser's answer decides: a photo of an earlier report is never reused.
    if photo and isinstance(value, dict) and value.get("id") == photo.id:
        return photo
    st.session_state.pop(kept, None)
    return None


def _keep(value: dict | None, name: str) -> None:
    if isinstance(value, dict) and value.get("photo"):
        try:
            st.session_state[name] = LivePhoto(str(value["id"]), base64.b64decode(value["photo"], validate=True))
        except (binascii.Error, KeyError, ValueError):
            st.session_state.pop(name, None)


def extra_photo(key: str):
    """A smaller, optional second photo from the device."""
    with st.expander("Add a photo from your device (optional)"):
        photo = st.file_uploader("Photo from your device", type=PHOTO_TYPES, key=key, label_visibility="collapsed")
        if photo:
            st.image(photo, use_container_width=True)
    return photo


def current_location(label: str, key: str) -> tuple[float, float] | None:
    """(latitude, longitude) once the person has pressed the button and allowed it."""
    value = _device(kind="location", label=label, max_accuracy=MAX_ACCURACY_METRES, height=160, key=key)
    return (value["lat"], value["lon"]) if isinstance(value, dict) else None
