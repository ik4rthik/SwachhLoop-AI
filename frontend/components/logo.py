"""
SwachhLoop SI — Logo
======================
The drawings are made by scripts/draw_logo.py, which also explains the shape.
"""

import base64
from functools import lru_cache
from pathlib import Path

_FOLDER = Path(__file__).resolve().parent.parent / "static"

BROWSER_ICON = str(_FOLDER / "logo-tile.png")


@lru_cache
def logo_html(on_dark: bool = False) -> str:
    """The mark as an image: burgundy with a green leaf, or white for dark backgrounds."""
    file = _FOLDER / ("logo-on-dark.svg" if on_dark else "logo.svg")
    data = base64.b64encode(file.read_bytes()).decode()
    return f'<img class="logo" src="data:image/svg+xml;base64,{data}" alt="">'
