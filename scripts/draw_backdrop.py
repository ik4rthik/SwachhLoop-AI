"""
Draws the pictures behind the landing and sign-in pages: dusk over the
backwaters, and the palms in front of it. The results are committed in
frontend/static, so this only needs to run again to change them:

    python scripts/draw_backdrop.py
"""

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

OUT = Path(__file__).resolve().parent.parent / "frontend" / "static"
W, H = 1920, 1200
HORIZON = int(H * 0.66)
SUN = (int(W * 0.745), int(H * 0.44))
rng = np.random.default_rng(11)


def rgb(code: str) -> np.ndarray:
    return np.array([int(code[i:i + 2], 16) for i in (1, 3, 5)], float)


def ramp(t: np.ndarray, stops: list[tuple[float, str]]) -> np.ndarray:
    at = [s[0] for s in stops]
    colours = np.array([rgb(s[1]) for s in stops])
    return np.stack([np.interp(t, at, colours[:, c]) for c in range(3)], -1)


def wave(length: int, scale: float, octaves: int, fade: float = 0.5) -> np.ndarray:
    """Smooth 1-D noise between about -1 and 1."""
    total, size = np.zeros(length), 1.0
    for o in range(octaves):
        knots = max(4, int(length / scale * 2 ** o)) + 3
        x = np.linspace(0, knots - 1.001, length)
        i, f = x.astype(int), x % 1
        f = f * f * (3 - 2 * f)
        points = rng.uniform(-1, 1, knots + 1)
        total += size * (points[i] * (1 - f) + points[i + 1] * f)
        size *= fade
    return total


def cloud(rows: int, cols: int) -> np.ndarray:
    """Wide, soft 2-D noise between 0 and 1."""
    total = np.zeros((H, W))
    for o in range(5):
        grid = rng.uniform(0, 255, (rows * 2 ** o, cols * 2 ** o)).astype("uint8")
        total += np.asarray(Image.fromarray(grid).resize((W, H), Image.BICUBIC), float) * 0.55 ** o
    return (total - total.min()) / (total.max() - total.min())


def backdrop() -> Image.Image:
    yy, xx = np.mgrid[0:H, 0:W].astype(float)
    sky = ramp(yy / HORIZON, [
        (0, "#22060F"), (.28, "#4A1323"), (.52, "#7E3143"), (.72, "#BE707A"), (.88, "#EBB9B4"), (1, "#F9E3DA"),
    ])

    # Thin cloud bands, lit from below near the sun
    bands = np.clip((cloud(5, 2) - .5) * 2.6, 0, 1) * np.clip(1.15 - yy / HORIZON, 0, 1) ** .6
    near = np.exp(-(((xx - SUN[0]) / 760) ** 2 + ((yy - SUN[1]) / 330) ** 2))
    lit = rgb("#D98C8E") * (1 - near[..., None]) + rgb("#FFE2D2") * near[..., None]
    sky = sky * (1 - .38 * bands[..., None]) + lit * .38 * bands[..., None]

    far = np.hypot(xx - SUN[0], yy - SUN[1])
    sky += (255 - sky) * (.62 * np.exp(-(far / 170) ** 1.15) + .22 * np.exp(-far / 520))[..., None]
    disc = np.clip((54 - far) / 2.5, 0, 1)[..., None]
    sky = sky * (1 - disc) + rgb("#FFF8F0") * disc

    # Five ridges; the far ones are paler, and each stands in its own mist
    ridges = [
        (.118, 34, 560, 5, "#D39599"), (.090, 28, 430, 5, "#B96F79"), (.062, 21, 330, 6, "#924455"),
        (.036, 13, 240, 6, "#6A273A"), (.014, 8, 150, 7, "#451321"),
    ]
    for n, (rise, tall, scale, octaves, colour) in enumerate(ridges):
        top = HORIZON - rise * H - tall * wave(W, scale * 2, octaves, .46)
        if n >= 3:  # tree tops
            top -= np.abs(wave(W, 34, 3, .6)) * (5 + 4 * (n - 3))
        cover = np.clip(yy - top[None, :], 0, 1) * (yy < HORIZON + 2)
        depth = np.clip((yy - top[None, :]) / (H * (.17 - .02 * n)), 0, 1)
        mist = depth ** 1.5 * (.80 - .13 * n)
        body = rgb(colour) * (1 - mist[..., None]) + rgb("#F6DCD6") * mist[..., None]
        glow = .30 * np.exp(-np.abs(xx - SUN[0]) / 420)[..., None] * (1 - n * .15)
        body = body * (1 - glow) + rgb("#FFE3D6") * glow
        sky = sky * (1 - cover[..., None]) + body * cover[..., None]

    # Water: the picture upside down, broken by ripples that grow towards us
    out = sky.copy()
    ripples = cloud(150, 4) - .5
    for y in range(HORIZON, H):
        d = (y - HORIZON) / (H - HORIZON)
        source = HORIZON - 1 - np.clip((y - HORIZON) * 1.35 + ripples[y] * (6 + 90 * d), 0, HORIZON - 1).astype(int)
        shift = np.clip(np.arange(W) + (ripples[y] * (4 + 46 * d)).astype(int), 0, W - 1)
        tint = .10 + .62 * d ** .75
        out[y] = sky[source, shift] * (1 - tint) + rgb("#2E0915") * tint
    below = yy >= HORIZON
    d = np.clip((yy - HORIZON) / (H - HORIZON), 0, 1)
    path = np.exp(-((xx - SUN[0]) / (46 + 210 * d)) ** 2) * np.clip((ripples + .10) * 5, 0, 1) * (1 - d) ** 1.1 * below
    out += (rgb("#FFF1E6") - out) * (.72 * path)[..., None]
    shore = np.exp(-((yy - HORIZON) / 20) ** 2) * .30
    out += (rgb("#FBE6DF") - out) * shore[..., None]

    out += rng.normal(0, 2.1, (H, W, 1))  # a little grain keeps the sky from banding
    return Image.fromarray(np.clip(out, 0, 255).astype("uint8"))


def palm(width: int, height: int, trees: list[tuple[float, float, float, float]], seed: int) -> Image.Image:
    """Palms as silhouettes. Each tree is (crown x, crown y, size, lean)."""
    local, k = np.random.default_rng(seed), 3
    image = Image.new("RGBA", (width * k, height * k), (30, 6, 15, 0))
    pen = ImageDraw.Draw(image)
    for cx, cy, size, lean in trees:
        cx, cy, s = cx * width * k, cy * height * k, size * k
        base, t = height * k * 1.02, np.linspace(0, 1, 60)
        spine_x = cx + lean * s * t ** 1.6 + 5 * k * np.sin(t * 3)
        spine_y = cy + (base - cy) * t
        half = s * (.022 + .018 * t ** 2)
        shade = (34, 7, 17, 255)
        pen.polygon([*zip(spine_x - half, spine_y), *zip((spine_x + half)[::-1], spine_y[::-1])], fill=shade)
        for angle in np.linspace(-212, 32, 15) + local.normal(0, 5, 15):
            a, length = np.radians(angle), s * local.uniform(.86, 1.14)
            u = np.linspace(0, 1, 64)
            droop = .22 + .50 * abs(np.cos(a)) + (.16 if np.sin(a) > -.1 else 0)
            x = cx + length * u * np.cos(a)
            y = cy + length * (u * np.sin(a) * .92 + droop * u ** 2.3)
            pen.line([*zip(x, y)], fill=shade, width=max(2, int(s * .009)))
            dx, dy = np.gradient(x), np.gradient(y)
            norm = np.hypot(dx, dy)
            for i in range(6, 64):
                leaf = s * .19 * np.sin(np.pi * min(1, u[i] * .86 + .14)) ** .6 * local.uniform(.7, 1.1)
                ux, uy = dx[i] / norm[i], dy[i] / norm[i]
                for side in (-1, 1):
                    ex = x[i] + leaf * (.74 * ux - side * .52 * uy)
                    ey = y[i] + leaf * (.74 * uy + side * .52 * ux) + leaf * .34
                    w = s * .0052
                    pen.polygon([(x[i] - w * ux, y[i] - w * uy), (x[i] + w * ux, y[i] + w * uy), (ex, ey)], fill=shade)
        for ox, oy in ((-.05, .05), (.045, .06), (0, .085), (-.02, .02)):
            r = s * .042
            pen.ellipse([cx + ox * s - r, cy + oy * s - r, cx + ox * s + r, cy + oy * s + r], fill=shade)
    return image.resize((width, height), Image.LANCZOS).filter(ImageFilter.GaussianBlur(.7))


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    backdrop().save(OUT / "backwater.webp", quality=80, method=6)
    palm(620, 1000, [(.27, .25, 265, -.16), (.62, .53, 165, .14)], 3).save(OUT / "palms-left.webp", quality=80, method=6)
    palm(620, 1000, [(.70, .19, 275, .20), (.33, .48, 170, -.12)], 8).save(OUT / "palms-right.webp", quality=80, method=6)
    for file in sorted(OUT.glob("*.webp")):
        print(file.name, file.stat().st_size // 1024, "KB")
