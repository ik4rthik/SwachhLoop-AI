"""Small frontend helpers."""

import re

import pytest

from frontend.components.map_widget import _build_svg_map
from frontend.services.api_client import _fmt_datetime
from frontend.services.location import directions_url, parse_coordinates


@pytest.mark.parametrize("text,expected", [
    ("10.1667, 76.4333", (10.1667, 76.4333)),
    ("(10.1667 76.4333)", (10.1667, 76.4333)),
    ("-10,-76.5", (-10.0, -76.5)),
])
def test_coordinates_are_read(text, expected):
    assert parse_coordinates(text) == (expected, None)


def test_blank_coordinates_are_allowed():
    assert parse_coordinates("  ") == (None, None)


@pytest.mark.parametrize("text", ["Kalady", "10.1", "10,76,5", "95, 76", "10, 190"])
def test_bad_coordinates_are_explained(text):
    coords, error = parse_coordinates(text)
    assert coords is None and error


@pytest.mark.parametrize("points", [
    [(10.1667, 76.4333)],
    [(10.17, 76.44), (10.15, 76.42)],
    [(10.1667, 76.4333), (10.5273, 76.2144)],  # Kalady and Thrissur together
])
def test_every_marker_is_inside_the_map(points):
    svg = _build_svg_map([{"lat": a, "lon": o, "type": "HIGH", "label": "x"} for a, o in points], 600, 260)
    dots = re.findall(r'cx="([-\d.]+)" cy="([-\d.]+)" r="10"', svg)
    assert len(dots) == len(points)
    assert all(0 <= float(x) <= 600 and 0 <= float(y) <= 260 for x, y in dots)


def test_marker_without_a_position_is_skipped():
    assert 'r="10"' not in _build_svg_map([{"lat": None, "lon": None, "label": "x"}])


def test_directions_use_gps_or_the_original_address():
    assert directions_url({"lat": 10.1, "lon": 76.4, "location": "x"}).endswith("destination=10.1%2C76.4")
    assert directions_url({"lat": None, "lon": None, "location": "A &amp; B"}).endswith("destination=A%20%26%20B")


@pytest.mark.parametrize("value", ["2026-01-01T20:00:00", "2026-01-01T20:00:00Z", "2026-01-02T01:30:00+05:30"])
def test_times_are_shown_in_kerala_time(value):
    assert _fmt_datetime(value) == "2 Jan 2026, 1:30 AM"
