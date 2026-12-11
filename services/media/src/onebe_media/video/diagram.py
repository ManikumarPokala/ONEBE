"""The schematic tactics board: zones, markers and routes from a ``tactical_map`` visual.

Follows design/brand/README.md, "Visual language": a quiet gridded board, zones as plain
rounded shapes, cover as a grey block, hatching for objective areas, side A as teal circles
and side B as ember triangles (never colour alone), routes as rounded strokes from an origin
node to the amber target ring with an ink centre, solid for the primary route and dotted for
alternatives. Layouts come from the data and must be generic or fictional
(GAME_IP_POLICY guardrail 3); nothing here draws a real map.

The same builder draws the board inside a video scene and as a still image for slides and
handouts, so all three media show the identical diagram. Sizes are designed for a
1216 px wide board and scale with the board.
"""

from __future__ import annotations

import itertools
import math
from collections.abc import Sequence
from dataclasses import dataclass, field

from manim import Line, Polygon, Square, VGroup, VMobject
from manim.constants import CapStyleType

from onebe_media.models import MapPath, Marker, TacticalMap, Zone
from onebe_media.theme import Theme
from onebe_media.video import canvas as cv
from onebe_media.video.canvas import Px

DESIGN_WIDTH = 1216.0
GRID_COLUMNS, GRID_ROWS = 32, 18
_CHAIN_EPSILON = 0.02  # normalised distance at which one path continues another


@dataclass(frozen=True, slots=True)
class Board:
    x: float
    y: float
    w: float
    h: float

    @property
    def s(self) -> float:
        return self.w / DESIGN_WIDTH

    def at(self, point: Sequence[float]) -> Px:
        return (self.x + point[0] * self.w, self.y + point[1] * self.h)


@dataclass
class MapDrawing:
    background: VGroup
    route: VMobject | None  # the primary route, drawn by the scene's one animation
    foreground: VGroup  # markers and labels, above every route
    legend: list[str] = field(default_factory=list)


def _primary_chain(paths: Sequence[MapPath]) -> list[MapPath]:
    """The primary route: the first movement path, plus movement paths that continue it."""
    movement = [p for p in paths if p.style == "movement"]
    if not movement:
        return [paths[0]] if paths else []
    chain = [movement[0]]
    remaining = movement[1:]
    while True:
        end = chain[-1].points[-1]
        follow = next((p for p in remaining if math.dist(p.points[0], end) <= _CHAIN_EPSILON), None)
        if follow is None:
            return chain
        chain.append(follow)
        remaining.remove(follow)


def _hatch(polygon: Sequence[Px], spacing: float) -> list[tuple[Px, Px]]:
    """45-degree hatch segments clipped to a polygon (even-odd), in px."""
    sums = [x + y for x, y in polygon]
    segments: list[tuple[Px, Px]] = []
    c = min(sums) + spacing / 2
    edges = list(zip(polygon, [*polygon[1:], polygon[0]], strict=True))
    while c < max(sums):
        hits: list[float] = []
        for (x1, y1), (x2, y2) in edges:
            f1, f2 = x1 + y1 - c, x2 + y2 - c
            if (f1 < 0) != (f2 < 0):
                t = f1 / (f1 - f2)
                hits.append(x1 + t * (x2 - x1))
        hits.sort()
        for a, b in zip(hits[::2], hits[1::2], strict=False):
            segments.append(((a, c - a), (b, c - b)))
        c += spacing
    return segments


def _inset(polygon: Sequence[Px], amount: float) -> list[Px]:
    cx = sum(p[0] for p in polygon) / len(polygon)
    cy = sum(p[1] for p in polygon) / len(polygon)
    out = []
    for x, y in polygon:
        d = math.hypot(x - cx, y - cy) or 1
        out.append((x - (x - cx) / d * amount, y - (y - cy) / d * amount))
    return out


def _zone(zone: Zone, board: Board, t: Theme) -> VGroup:
    s = board.s
    pts = [board.at(p) for p in zone.polygon]
    styles: dict[str, tuple[str | None, str | None, str]] = {
        # style: (fill, stroke, label colour)
        "ground": (t.color("board"), None, t.color("muted")),
        "building": (t.color("surface"), t.color("muted"), t.color("muted")),
        "cover": (t.color("grid"), None, t.color("muted")),
        "objective": (t.color("surface"), t.color("ember"), t.color("ink")),
        "danger": (t.color("color.bg.danger"), t.color("danger"), t.color("danger")),
        "safe": (t.color("route_tint"), t.color("route"), t.color("route_dark")),
        "water": (t.color("color.bg.info"), None, t.color("info")),
    }
    fill, stroke_hex, label_hex = styles[zone.style]
    group = VGroup()
    shape = Polygon(*[cv.pos(*p) for p in pts])
    shape.round_corners(radius=cv.length(10 * s))
    shape.set_fill(cv.color(fill) if fill else None, opacity=1 if fill else 0)
    if stroke_hex:
        shape.set_stroke(cv.color(stroke_hex), width=cv.stroke(3 * s))
    else:
        shape.set_stroke(width=0)
    group.add(shape)
    if zone.style == "objective":
        for a, b in _hatch(_inset(pts, 6 * s), 22 * s):
            group.add(cv.line(a, b, t.color("ember"), 2 * s, opacity=0.4))
        group.add(shape.copy().set_fill(opacity=0))  # crisp border above the hatching
    if zone.label:
        style = t.video_type("small").scaled(s)
        style = style.weighted(600)
        left = min(p[0] for p in pts)
        bottom = max(p[1] for p in pts)
        group.add(cv.text_line(zone.label, style, label_hex, left + 18 * s, bottom - 18 * s))
    return group


def _route_mob(points: Sequence[Px], s: float) -> VMobject:
    return cv.rounded_polyline(points, 44 * s)


def _path(path: MapPath, board: Board, t: Theme, primary: bool) -> VMobject:
    s = board.s
    mob = _route_mob([board.at(p) for p in path.points], s)
    teal, muted, ink = t.color("teal"), t.color("muted"), t.color("ink")
    if path.style == "movement":
        return cv.style_stroke(mob, teal, 8 * s)
    if path.style == "rotation":
        return cv.dotted(mob, teal, 8 * s) if not primary else cv.style_stroke(mob, teal, 8 * s)
    if path.style == "line_of_sight":
        return cv.dashed(mob, muted, 3 * s, 18 * s)
    if path.style == "throwable":
        return cv.dotted(mob, ink, 5 * s)
    return cv.dotted(mob, muted, 6 * s)  # retreat


def _path_label(path: MapPath, board: Board, t: Theme) -> VMobject | None:
    if not path.label:
        return None
    s = board.s
    pts = [board.at(p) for p in path.points]
    a, b = max(itertools.pairwise(pts), key=lambda ab: math.dist(*ab))
    mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
    dx, dy = b[0] - a[0], b[1] - a[1]
    style = t.video_type("small").scaled(s)
    style = style.weighted(650)
    if abs(dx) >= abs(dy):  # mostly horizontal: label above the line, centred
        return cv.text_line(path.label, style, t.color("ink"), mx, my - 22 * s, align="center")
    return cv.text_line(path.label, style, t.color("ink"), mx + 24 * s, my + style.size * 0.35)


def _marker(marker: Marker, board: Board, t: Theme) -> VGroup:
    s = board.s
    c = board.at(marker.at)
    surface = t.color("surface")
    group = VGroup()
    if marker.role == "ally":
        group.add(cv.disc(c, 17 * s, t.color("teal"), outline=surface, outline_px=4 * s))
    elif marker.role == "enemy":
        group.add(cv.triangle(c, 22 * s, t.color("ember"), outline=surface, outline_px=4 * s))
    elif marker.role == "objective":
        group.add(*target(c, s, t))
    elif marker.role == "item":
        sq = Square(side_length=cv.length(16 * s)).rotate(math.pi / 4).move_to(cv.pos(*c))
        sq.set_fill(cv.color(t.color("ink")), opacity=1).set_stroke(width=0)
        group.add(sq)
    else:
        group.add(cv.ring(c, 12 * s, t.color("muted"), 4 * s, fill=surface))
    if marker.label:
        style = t.video_type("small").scaled(s)
        style = style.weighted(500)
        group.add(
            cv.text_line(
                marker.label, style, t.color("ink"), c[0] + 32 * s, c[1] + style.size * 0.35
            )
        )
    return group


def target(center: Px, s: float, t: Theme) -> list[VMobject]:
    """The amber target ring with an ink centre (brand rule: amber is never alone on light)."""
    return [
        cv.ring(center, 22 * s, t.color("marker"), 8 * s, fill=t.color("surface")),
        cv.disc(center, 7 * s, t.color("ink")),
    ]


def build_map(data: TacticalMap, board: Board, t: Theme) -> MapDrawing:
    s = board.s
    background = VGroup()
    background.add(
        cv.rect(
            board.x,
            board.y,
            board.w,
            board.h,
            t.color("surface"),
            radius=t.radius["md"] * 2 * s,
            stroke_hex=t.color("grid"),
            stroke_px=2 * s,
        )
    )
    for i in range(1, GRID_COLUMNS):
        x = board.x + board.w * i / GRID_COLUMNS
        background.add(cv.line((x, board.y), (x, board.y + board.h), t.color("grid"), 1.5 * s))
    for j in range(1, GRID_ROWS):
        y = board.y + board.h * j / GRID_ROWS
        background.add(cv.line((board.x, y), (board.x + board.w, y), t.color("grid"), 1.5 * s))
    for zone in data.zones:
        background.add(_zone(zone, board, t))

    chain = _primary_chain(data.paths)
    chain_ids = {p.id for p in chain}
    for path in data.paths:
        if path.id not in chain_ids:
            background.add(_path(path, board, t, primary=False))

    route: VMobject | None = None
    foreground = VGroup()
    if chain:
        points: list[Px] = []
        for path in chain:
            pts = [board.at(p) for p in path.points]
            points.extend(pts if not points else pts[1:])
        route = cv.style_stroke(_route_mob(points, s), t.color("teal"), 8 * s)
        if chain[0].style not in {"movement", "rotation"}:
            route = _path(chain[0], board, t, primary=True)
        foreground.add(
            cv.disc(
                points[0], 13 * s, t.color("teal"), outline=t.color("surface"), outline_px=4 * s
            )
        )
        end = chain[-1].points[-1]
        has_objective = any(
            m.role == "objective" and math.dist(m.at, end) <= _CHAIN_EPSILON for m in data.markers
        )
        if not has_objective:
            foreground.add(*target(points[-1], s, t))
    for path in data.paths:
        if path.style in {"movement", "rotation"} and path.id not in chain_ids:
            foreground.add(
                cv.disc(
                    board.at(path.points[0]),
                    11 * s,
                    t.color("teal"),
                    outline=t.color("surface"),
                    outline_px=3 * s,
                )
            )
    for marker in data.markers:
        foreground.add(_marker(marker, board, t))
    for path in data.paths:
        label = _path_label(path, board, t)
        if label is not None:
            foreground.add(label)

    roles = {m.role for m in data.markers}
    styles = {p.style for p in data.paths}
    legend = []
    if "ally" in roles:
        legend.append("side_a")
    if "enemy" in roles:
        legend.append("side_b")
    if chain:
        legend.append("primary")
    if styles & {"rotation", "retreat", "throwable"}:
        legend.append("alternative")
    if "line_of_sight" in styles:
        legend.append("sight")
    if chain or "objective" in roles:
        legend.append("target")
    return MapDrawing(background=background, route=route, foreground=foreground, legend=legend)


LEGEND_TEXT = {
    "side_a": "Side A",
    "side_b": "Side B",
    "primary": "Primary route",
    "alternative": "Alternative route",
    "sight": "Line of sight",
    "target": "Target",
}


def legend_swatch(kind: str, center: Px, t: Theme) -> VGroup:
    """A legend symbol at the design size (s = 1), centred on ``center``."""
    x, y = center
    group = VGroup()
    if kind == "side_a":
        group.add(cv.disc(center, 15, t.color("teal")))
    elif kind == "side_b":
        group.add(cv.triangle((x, y + 2), 19, t.color("ember")))
    elif kind == "primary":
        group.add(cv.line((x - 22, y), (x + 22, y), t.color("teal"), 8))
        group[-1].cap_style = CapStyleType.ROUND
    elif kind == "alternative":
        group.add(cv.dotted(Line(cv.pos(x - 24, y), cv.pos(x + 24, y)), t.color("teal"), 8, 2.0))
    elif kind == "sight":
        group.add(cv.dashed(Line(cv.pos(x - 22, y), cv.pos(x + 22, y)), t.color("muted"), 3, 18))
    else:
        group.add(*target(center, 0.85, t))
    return group
