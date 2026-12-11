"""Code-rendered SVG schematics for tactical maps (E13-S01, GAME_IP_POLICY guardrail 3)."""

from __future__ import annotations

from html import escape
from pathlib import Path

from onebe_media.models import MapPath, Marker, TacticalMap, Zone
from onebe_media.theme import Theme, theme

_WIDTH = 1600
_HEIGHT = 900
_BOARD_X = 64
_BOARD_Y = 124
_BOARD_W = 1472
_BOARD_H = 712

_ZONE_COLORS = {
    "ground": ("board", "grid"),
    "building": ("surface", "muted"),
    "cover": ("grid", "muted"),
    "objective": ("surface", "ember"),
    "danger": ("color.bg.danger", "danger"),
    "safe": ("route_tint", "route"),
    "water": ("color.bg.info", "info"),
}

_PATH_COLORS = {
    "movement": "teal",
    "rotation": "route",
    "line_of_sight": "muted",
    "throwable": "marker",
    "retreat": "ember",
}

_MARKER_COLORS = {
    "ally": "teal",
    "enemy": "ember",
    "objective": "route",
    "item": "marker",
    "point_of_interest": "info",
}


def _to_svg_pt(pt: tuple[float, float]) -> tuple[float, float]:
    return (
        _BOARD_X + pt[0] * _BOARD_W,
        _BOARD_Y + pt[1] * _BOARD_H,
    )


def _zone_svg(zone: Zone, t: Theme) -> str:
    fill_tok, stroke_tok = _ZONE_COLORS.get(zone.style, ("surface", "grid"))
    fill = t.color(fill_tok)
    stroke = t.color(stroke_tok)
    pts = [_to_svg_pt(p) for p in zone.polygon]
    points_attr = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    parts = [
        f'<polygon points="{points_attr}" fill="{fill}" stroke="{stroke}" stroke-width="3" '
        f'stroke-linejoin="round" />'
    ]
    if zone.label and pts:
        cx = sum(x for x, _ in pts) / len(pts)
        cy = sum(y for _, y in pts) / len(pts)
        parts.append(
            f'<text x="{cx:.1f}" y="{cy:.1f}" text-anchor="middle" dominant-baseline="middle" '
            f'fill="{t.color("ink")}" font-family="{escape(t.font_family)}, sans-serif" '
            f'font-size="22" font-weight="600">{escape(zone.label)}</text>'
        )
    return "\n  ".join(parts)


def _path_svg(path: MapPath, t: Theme) -> str:
    stroke = t.color(_PATH_COLORS.get(path.style, "route"))
    pts = [_to_svg_pt(p) for p in path.points]
    points_attr = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    dashed = ' stroke-dasharray="12 8"' if path.style in {"line_of_sight", "throwable"} else ""
    out = [
        f'<polyline points="{points_attr}" fill="none" stroke="{stroke}" stroke-width="5" '
        f'stroke-linecap="round" stroke-linejoin="round"{dashed} />'
    ]
    if path.label and pts:
        mid = pts[len(pts) // 2]
        out.append(
            f'<text x="{mid[0]:.1f}" y="{mid[1] - 12:.1f}" text-anchor="middle" '
            f'fill="{stroke}" font-family="{escape(t.font_family)}, sans-serif" '
            f'font-size="18" font-weight="600">{escape(path.label)}</text>'
        )
    return "\n  ".join(out)


def _marker_svg(marker: Marker, t: Theme) -> str:
    cx, cy = _to_svg_pt(marker.at)
    fill = t.color(_MARKER_COLORS.get(marker.role, "info"))
    out = [
        f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="14" fill="{fill}" '
        f'stroke="{t.color("surface")}" stroke-width="3" />'
    ]
    if marker.label:
        out.append(
            f'<text x="{cx + 22:.1f}" y="{cy + 6:.1f}" fill="{t.color("ink")}" '
            f'font-family="{escape(t.font_family)}, sans-serif" '
            f'font-size="20" font-weight="600">{escape(marker.label)}</text>'
        )
    return "\n  ".join(out)


def render_tactical_map_svg(data: TacticalMap, out_svg: Path | None = None) -> str:
    """Render an original tactical schematic SVG using brand tokens (zero extracted assets)."""
    t = theme()
    grid_lines: list[str] = []
    for i in range(1, 8):
        gx = _BOARD_X + (_BOARD_W * i) / 8
        grid_lines.append(
            f'<line x1="{gx:.1f}" y1="{_BOARD_Y}" x2="{gx:.1f}" y2="{_BOARD_Y + _BOARD_H}" '
            f'stroke="{t.color("grid")}" stroke-width="1" stroke-opacity="0.6" />'
        )
    for j in range(1, 5):
        gy = _BOARD_Y + (_BOARD_H * j) / 5
        grid_lines.append(
            f'<line x1="{_BOARD_X}" y1="{gy:.1f}" x2="{_BOARD_X + _BOARD_W}" y2="{gy:.1f}" '
            f'stroke="{t.color("grid")}" stroke-width="1" stroke-opacity="0.6" />'
        )

    title_text = escape(data.title or "Tactical schematic")
    grid_block = "\n  ".join(grid_lines)
    zones_block = "\n  ".join(_zone_svg(z, t) for z in data.zones)
    paths_block = "\n  ".join(_path_svg(p, t) for p in data.paths)
    markers_block = "\n  ".join(_marker_svg(m, t) for m in data.markers)

    font_attr = f"{escape(t.font_family)}, sans-serif"
    svg = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {_WIDTH} {_HEIGHT}" '
        f'width="{_WIDTH}" height="{_HEIGHT}" role="img" aria-label="{title_text}">\n'
        f'  <rect width="{_WIDTH}" height="{_HEIGHT}" fill="{t.color("board")}" />\n'
        f'  <text x="{_BOARD_X}" y="72" fill="{t.color("ink")}" '
        f'font-family="{font_attr}" font-size="34" font-weight="700">{title_text}</text>\n'
        f'  <rect x="{_BOARD_X}" y="{_BOARD_Y}" width="{_BOARD_W}" height="{_BOARD_H}" '
        f'rx="16" fill="{t.color("surface")}" stroke="{t.color("grid")}" stroke-width="2" />\n'
        f"  {grid_block}\n"
        f"  {zones_block}\n"
        f"  {paths_block}\n"
        f"  {markers_block}\n"
        f'  <text x="{_BOARD_X}" y="{_HEIGHT - 24}" fill="{t.color("muted")}" '
        f'font-family="{font_attr}" font-size="18">'
        "Original schematic, not a real map layout.</text>\n"
        "</svg>\n"
    )
    if out_svg is not None:
        out_svg.parent.mkdir(parents=True, exist_ok=True)
        out_svg.write_text(svg, encoding="utf-8")
    return svg
