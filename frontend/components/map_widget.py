import math

from frontend.components.cards import card, empty, section


# Priority / type → color mapping
MARKER_COLORS = {
    "CRITICAL": "#AE1E1E",
    "HIGH":     "#D2691E",
    "MEDIUM":   "#6B2737",
    "LOW":      "#2C6447",
    "RESOLVED": "#8A6670",
    "CLEANER":  "#1565c0",
    "USER":     "#6B2737",
}


# Kalady town centre, and the smallest area shown around it (degrees, about 3 km)
KALADY_LAT, KALADY_LON = 10.1667, 76.4333
MIN_HALF_SPAN = 0.015
EDGE_PADDING_PX = 24


def _projector(points: list[tuple[float, float]], width: int, height: int):
    """Map lat/lon to pixels, centred on Kalady and zoomed to fit every point."""
    lon_scale = math.cos(math.radians(KALADY_LAT))
    half_lat = max([MIN_HALF_SPAN, *(abs(lat - KALADY_LAT) for lat, _ in points)])
    half_lon = max([MIN_HALF_SPAN, *(abs(lon - KALADY_LON) for _, lon in points)]) * lon_scale
    pixels_per_degree = min(
        (width / 2 - EDGE_PADDING_PX) / half_lon,
        (height / 2 - EDGE_PADDING_PX) / half_lat,
    )

    def project(lat: float, lon: float) -> tuple[float, float]:
        x = width / 2 + (lon - KALADY_LON) * lon_scale * pixels_per_degree
        y = height / 2 - (lat - KALADY_LAT) * pixels_per_degree
        return x, y

    return project


def _build_svg_map(markers: list[dict], width: int = 600, height: int = 260) -> str:
    """Schematic map of marker positions. Labels must already be HTML-escaped."""
    located = [m for m in markers if m.get("lat") is not None and m.get("lon") is not None]
    project = _projector([(m["lat"], m["lon"]) for m in located], width, height)

    marker_svgs = []
    for m in located:
        x, y = project(m["lat"], m["lon"])
        color = MARKER_COLORS.get(m.get("type", "LOW"), "#8A6670")
        marker_svgs.append(
            f'<g><title>{m.get("label", "")}</title>'
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="16" fill="{color}" opacity="0.15"/>'
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="10" fill="{color}" stroke="white" stroke-width="2" opacity="0.9"/></g>'
        )

    markers_svg = "".join(marker_svgs)

    grid_lines = []
    for i in range(0, width, 60):
        grid_lines.append(f'<line x1="{i}" y1="0" x2="{i}" y2="{height}" stroke="#E9D3CF" stroke-width="0.5"/>')
    for j in range(0, height, 45):
        grid_lines.append(f'<line x1="0" y1="{j}" x2="{width}" y2="{j}" stroke="#E9D3CF" stroke-width="0.5"/>')
    grid = "".join(grid_lines)

    svg = (
        f'<svg viewBox="0 0 {width} {height}" xmlns="http://www.w3.org/2000/svg" style="max-height:{height}px;">'
        f'<rect width="{width}" height="{height}" fill="#F4E6E3"/>'
        f'{grid}'
        f'<line x1="{width//2}" y1="0" x2="{width//2}" y2="{height}" stroke="#E0C2BE" stroke-width="3"/>'
        f'<line x1="0" y1="{height//2}" x2="{width}" y2="{height//2}" stroke="#E0C2BE" stroke-width="3"/>'
        f'<line x1="80" y1="0" x2="{width-80}" y2="{height}" stroke="#E0C2BE" stroke-width="1.5" opacity="0.6"/>'
        f'{markers_svg}'
        f'<text x="{width-14}" y="{height-12}" text-anchor="end" font-size="13" fill="#6A424D">Positions around Kalady · streets not shown</text>'
        f'</svg>'
    )
    return svg


def render_map(markers: list[dict], height: int = 260, title: str = "", show_legend: bool = True) -> None:
    kinds = dict.fromkeys(m.get("type", "LOW") for m in markers) if show_legend else {}
    legend = "".join(f'<span><i style="background:{MARKER_COLORS.get(k, "#8A6670")}"></i>{k.title()}</span>' for k in kinds)
    if title:
        section(title)
    if not any(m.get("lat") is not None and m.get("lon") is not None for m in markers):
        empty("Nothing to show on the map yet.")
        return
    card(_build_svg_map(markers, height=height) + (f'<div class="legend">{legend}</div>' if legend else ""), tone="map")
