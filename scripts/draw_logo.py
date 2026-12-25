"""
Draws the SwachhLoop logo files. Run it again after changing the shape:

    python scripts/draw_logo.py

The mark is one unbroken line, like one report followed to its end:
  - the dot is the reported place;
  - the four curves are the four stages: report, assign, clean, approve;
  - together they turn back on themselves like a loop, and form an S for
    Swachh ("clean");
  - the line ends in a leaf, the clean place.
"""

import math
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
WINE, WHITE, ROSE, GREEN = "#6B2737", "#FFFFFF", "#F6C9C4", "#3E7D5A"
C, R, WIDTH, DOT = 24, 17, 4.6, 3.9
START, END = 10, 172  # degrees on the ring, clockwise from the right


def ring(angle: float, r: float = R) -> tuple[float, float]:
    a = math.radians(angle)
    return C + r * math.cos(a), C + r * math.sin(a)


def leaf() -> list[tuple[float, float]]:
    """Base, control, tip, control: two curves, the outer one fuller."""
    return [(7.4, 28), (-1.5, 17.5), (9.4, 8.2), (15.5, 19)]


def svg_parts() -> tuple[str, str, str]:
    (sx, sy), (ex, ey) = ring(START), ring(END)
    line = (
        f"M{sx:.2f} {sy:.2f}A{R} {R} 0 0 0 {C} {C - R}A{R / 2} {R / 2} 0 0 0 {C} {C}"
        f"A{R / 2} {R / 2} 0 0 1 {C} {C + R}A{R} {R} 0 0 1 {ex:.2f} {ey:.2f}"
    )
    b, c1, t, c2 = leaf()
    blade = f"M{b[0]:.2f} {b[1]:.2f}Q{c1[0]:.2f} {c1[1]:.2f} {t[0]:.2f} {t[1]:.2f}Q{c2[0]:.2f} {c2[1]:.2f} {b[0]:.2f} {b[1]:.2f}Z"
    return line, blade, f'cx="{sx:.2f}" cy="{sy:.2f}" r="{DOT}"'


def svg(line: str, leaf_colour: str, tile: str | None = None) -> str:
    path, blade, dot = svg_parts()
    back = f'<rect width="48" height="48" rx="11" fill="{tile}"/>' if tile else ""
    fit = ' transform="translate(24 24) scale(.76) translate(-24 -24)"' if tile else ""
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48" role="img" aria-label="SwachhLoop SI">'
        f'{back}<g{fit}><path d="{path}" fill="none" stroke="{line}" stroke-width="{WIDTH}"/>'
        f'<circle {dot} fill="{line}"/><path d="{blade}" fill="{leaf_colour}"/></g></svg>\n'
    )


def png(size: int, line: str, leaf_colour: str, tile: str | None = None) -> Image.Image:
    k = 8 if size < 300 else 3
    px = size * k
    unit = px / 48
    zoom = .76 if tile else 1

    def at(p: tuple[float, float]) -> tuple[float, float]:
        return tuple((C + (v - C) * zoom) * unit for v in p)

    image = Image.new("RGBA", (px, px), (0, 0, 0, 0))
    pen = ImageDraw.Draw(image)
    if tile:
        pen.rounded_rectangle([0, 0, px - 1, px - 1], radius=11 * unit, fill=tile)
    steps = [n / 300 for n in range(301)]
    points = [ring(START - (START + 90) * t) for t in steps]
    points += [(C - R / 2 * math.sin(math.pi * t), C - R / 2 - R / 2 * math.cos(math.pi * t)) for t in steps]
    points += [(C + R / 2 * math.sin(math.pi * t), C + R / 2 - R / 2 * math.cos(math.pi * t)) for t in steps]
    points += [ring(90 + (END - 90) * t) for t in steps]

    def blob(p: tuple[float, float], r: float, colour: str) -> None:
        (x, y), r = at(p), r * zoom * unit
        pen.ellipse([x - r, y - r, x + r, y + r], fill=colour)

    for p in points:
        blob(p, WIDTH / 2, line)
    blob(ring(START), DOT, line)
    b, c1, t, c2 = leaf()
    edge = [tuple((1 - u) ** 2 * p[i] + 2 * u * (1 - u) * q[i] + u * u * r[i] for i in (0, 1))
            for p, q, r in ((b, c1, t), (t, c2, b)) for u in steps]
    pen.polygon([at(p) for p in edge], fill=leaf_colour)
    return image.resize((size, size), Image.LANCZOS)


if __name__ == "__main__":
    out = ROOT / "frontend" / "static"
    (out / "logo.svg").write_text(svg(WINE, GREEN), encoding="utf-8")
    (out / "logo-on-dark.svg").write_text(svg(WHITE, ROSE), encoding="utf-8")
    (out / "logo-tile.svg").write_text(svg(WHITE, ROSE, WINE), encoding="utf-8")
    png(512, WHITE, ROSE, WINE).save(out / "logo-tile.png", optimize=True)
    path, blade, dot = svg_parts()
    print(f"{path}\n{blade}\n{dot}")
