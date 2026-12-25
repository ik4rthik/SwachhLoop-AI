"""
SwachhLoop SI — Location Helpers
==================================
"""

import html
import re
from urllib.parse import quote

_PAIR = re.compile(r"\s*\(?\s*(-?\d+(?:\.\d+)?)\s*[,\s]\s*(-?\d+(?:\.\d+)?)\s*\)?\s*")


def parse_coordinates(text: str | None) -> tuple[tuple[float, float] | None, str | None]:
    """Read "lat, lon". Returns (coordinates, error); blank input is not an error."""
    if not text or not text.strip():
        return None, None
    match = _PAIR.fullmatch(text)
    if not match:
        return None, "Enter GPS coordinates as two numbers, for example 10.1667, 76.4333."
    lat, lon = float(match[1]), float(match[2])
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None, "Those GPS coordinates are outside the valid range."
    return (lat, lon), None


def directions_url(task: dict) -> str:
    """Google Maps directions to a task, by GPS when known, else by address."""
    if task.get("lat") is not None and task.get("lon") is not None:
        destination = f"{task['lat']},{task['lon']}"
    else:
        destination = html.unescape(task["location"])
    return f"https://www.google.com/maps/dir/?api=1&destination={quote(destination)}"
