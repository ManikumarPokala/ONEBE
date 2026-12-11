"""Drawing helpers for the 1920x1080 video canvas.

Templates are laid out in pixels with the origin at the top left, like the design files,
and converted to Manim's units here (the frame is 8 units tall, so 1 unit = 135 px). Text is
set line by line and positioned by baseline, with the token line height, so type sits on a
consistent rhythm instead of Pango's default leading.
"""

from __future__ import annotations

import statistics
from collections.abc import Sequence
from dataclasses import dataclass
from functools import cache
from typing import Literal

import numpy as np
from manim import (
    Circle,
    DashedVMobject,
    Line,
    ManimColor,
    MarkupText,
    Polygon,
    RoundedRectangle,
    Text,
    VGroup,
    VMobject,
)
from manim.constants import CapStyleType, LineJointType

from onebe_media import fonts
from onebe_media.theme import TypeStyle

WIDTH, HEIGHT, FPS = 1920, 1080, 30
UNIT = HEIGHT / 8  # px per Manim unit
STROKE_PX = UNIT * 0.01  # px per Manim stroke_width unit (Cairo line width multiple)

Px = tuple[float, float]


def pos(x: float, y: float) -> np.ndarray:
    return np.array([(x - WIDTH / 2) / UNIT, (HEIGHT / 2 - y) / UNIT, 0.0])


def length(px: float) -> float:
    return px / UNIT


def stroke(px: float) -> float:
    return px / STROKE_PX


def color(hex_value: str) -> ManimColor:
    return ManimColor(hex_value)


# --- Text ---------------------------------------------------------------------------------
@cache
def _font_size_per_em_px() -> float:
    """Manim font_size that gives a 1 px em, measured once from Archivo's cap height."""
    fonts.register_for_pango()
    probe = Text("H", font=fonts.FAMILY, font_size=100)
    _, _, cap = fonts.vertical_metrics()
    em_px = probe.height * UNIT / cap
    return 100 / em_px


def _escape(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _baseline_of(mob: VMobject) -> float:
    """Baseline (Manim y) of a single text line: the median glyph bottom.

    Most glyphs sit on the baseline; descenders and raised punctuation are outliers that the
    median ignores.
    """
    bottoms = [g.get_bottom()[1] for g in mob.submobjects if g.has_points()]
    return float(statistics.median(bottoms)) if bottoms else float(mob.get_bottom()[1])


def text_line(
    text: str,
    style: TypeStyle,
    fill: str,
    x: float,
    baseline: float,
    align: Literal["left", "center", "right"] = "left",
) -> VMobject:
    fonts.register_for_pango()
    markup = (
        f'<span font_desc="{fonts.FAMILY} @wght={style.weight},wdth={style.width:g}">'
        f"{_escape(text)}</span>"
    )
    mob = MarkupText(markup, font_size=style.size * _font_size_per_em_px(), color=color(fill))
    dy = pos(0, baseline)[1] - _baseline_of(mob)
    mob.shift(np.array([0.0, dy, 0.0]))
    if align == "left":
        mob.shift(np.array([pos(x, 0)[0] - mob.get_left()[0], 0.0, 0.0]))
    elif align == "right":
        mob.shift(np.array([pos(x, 0)[0] - mob.get_right()[0], 0.0, 0.0]))
    else:
        mob.shift(np.array([pos(x, 0)[0] - mob.get_center()[0], 0.0, 0.0]))
    return mob


@dataclass(frozen=True, slots=True)
class TextBlock:
    group: VGroup
    lines: list[str]
    first_baseline: float
    last_baseline: float

    @property
    def bottom(self) -> float:
        return self.last_baseline


def first_baseline(top: float, style: TypeStyle) -> float:
    """Baseline of the first line of a block whose line box starts at ``top`` (CSS model)."""
    ascent, descent, _ = fonts.vertical_metrics()
    content = (ascent + descent) * style.size
    return top + (style.line_height - content) / 2 + ascent * style.size


def wrap(text: str, style: TypeStyle, max_width: float, balance: bool = True) -> list[str]:
    """Wrap to ``max_width``; with ``balance``, even out line lengths (fonts.wrap_balanced)."""
    # 2 % allowance: the measurement has no kerning, Pango does.
    fn = fonts.wrap_balanced if balance else fonts.wrap
    return fn(text, style.size, style.weight, style.width, max_width * 0.98)


def fits(lines: Sequence[str], style: TypeStyle, max_width: float) -> bool:
    """Whether every line fits ``max_width`` (a word longer than the line does not)."""
    return fonts.fits_width(list(lines), style.size, style.weight, style.width, max_width)


def text_block(
    text: str | Sequence[str],
    style: TypeStyle,
    fill: str,
    x: float,
    baseline: float,
    max_width: float,
    align: Literal["left", "center", "right"] = "left",
) -> TextBlock:
    lines = wrap(text, style, max_width) if isinstance(text, str) else list(text)
    group = VGroup()
    for index, line in enumerate(lines):
        group.add(text_line(line, style, fill, x, baseline + index * style.line_height, align))
    return TextBlock(group, lines, baseline, baseline + (len(lines) - 1) * style.line_height)


class LayoutError(ValueError):
    """Text does not fit a template's safe area at any step of its type ladder."""


def fit_style(
    text: str, ladder: Sequence[tuple[TypeStyle, int]], max_width: float, what: str = "text"
) -> tuple[TypeStyle, list[str]]:
    """The first ``(style, max lines)`` step of ``ladder`` that sets ``text``.

    Raises :class:`LayoutError` when no step fits, instead of letting text overflow.
    """
    for style, max_lines in ladder:
        lines = wrap(text, style, max_width)
        if len(lines) <= max_lines and fits(lines, style, max_width):
            return style, lines
    raise LayoutError(f"{what} {text[:40]!r}... does not fit at any type size; shorten it")


# --- Shapes -------------------------------------------------------------------------------
def _outline(mob: VMobject, hex_value: str | None, px: float) -> None:
    if hex_value:
        mob.set_stroke(color(hex_value), width=stroke(px))
    else:
        mob.set_stroke(width=0)


def rect(
    x: float,
    y: float,
    w: float,
    h: float,
    fill: str | None,
    *,
    radius: float = 0,
    stroke_hex: str | None = None,
    stroke_px: float = 0,
) -> VMobject:
    shape = (
        RoundedRectangle(corner_radius=length(radius), width=length(w), height=length(h))
        if radius
        else Polygon(pos(x, y), pos(x + w, y), pos(x + w, y + h), pos(x, y + h))
    )
    shape.move_to(pos(x + w / 2, y + h / 2))
    shape.set_fill(color(fill) if fill else None, opacity=1 if fill else 0)
    _outline(shape, stroke_hex, stroke_px)
    return shape


def line(a: Px, b: Px, hex_value: str, px: float, opacity: float = 1.0) -> Line:
    mob = Line(pos(*a), pos(*b))
    mob.set_stroke(color(hex_value), width=stroke(px), opacity=opacity)
    return mob


def disc(
    center: Px, radius: float, fill: str, *, outline: str | None = None, outline_px: float = 0
) -> Circle:
    mob = Circle(radius=length(radius)).move_to(pos(*center))
    mob.set_fill(color(fill), opacity=1)
    _outline(mob, outline, outline_px)
    return mob


def ring(center: Px, radius: float, stroke_hex: str, px: float, fill: str | None = None) -> Circle:
    mob = Circle(radius=length(radius)).move_to(pos(*center))
    mob.set_fill(color(fill) if fill else None, opacity=1 if fill else 0)
    mob.set_stroke(color(stroke_hex), width=stroke(px))
    return mob


def triangle(
    center: Px, radius: float, fill: str, *, outline: str | None = None, outline_px: float = 0
) -> Polygon:
    cx, cy = center
    points = [
        pos(cx + radius * np.cos(a), cy - radius * np.sin(a))
        for a in (np.pi / 2, np.pi / 2 + 2 * np.pi / 3, np.pi / 2 + 4 * np.pi / 3)
    ]
    mob = Polygon(*points)
    mob.set_fill(color(fill), opacity=1)
    _outline(mob, outline, outline_px)
    mob.joint_type = LineJointType.ROUND
    return mob


def arrowhead(tip: Px, tail: Px, size: float, fill: str) -> Polygon:
    """A filled arrowhead with its point at ``tip``, aimed along ``tail`` -> ``tip``."""
    dx, dy = tip[0] - tail[0], tip[1] - tail[1]
    norm = float(np.hypot(dx, dy)) or 1.0
    ux, uy = dx / norm, dy / norm
    base = (tip[0] - ux * size, tip[1] - uy * size)
    half = size * 0.6
    points = [
        pos(*tip),
        pos(base[0] - uy * half, base[1] + ux * half),
        pos(base[0] + uy * half, base[1] - ux * half),
    ]
    mob = Polygon(*points)
    mob.set_fill(color(fill), opacity=1).set_stroke(width=0)
    return mob


def rounded_polyline(points: Sequence[Px], radius: float) -> VMobject:
    """An open polyline with circular-looking corners, in px."""
    mob = VMobject()
    pts = [np.array(pos(*p)) for p in points]
    r = length(radius)
    mob.start_new_path(pts[0])
    for i in range(1, len(pts) - 1):
        prev, vertex, nxt = pts[i - 1], pts[i], pts[i + 1]
        d_in = vertex - prev
        d_out = nxt - vertex
        len_in, len_out = np.linalg.norm(d_in), np.linalg.norm(d_out)
        if len_in == 0 or len_out == 0:
            continue
        cut = min(r, len_in / 2, len_out / 2)
        a = vertex - d_in / len_in * cut
        b = vertex + d_out / len_out * cut
        mob.add_line_to(a)
        k = 0.5523  # cubic approximation of a quarter circle
        mob.add_cubic_bezier_curve_to(a + (vertex - a) * k, b + (vertex - b) * k, b)
    mob.add_line_to(pts[-1])
    return mob


def style_stroke(mob: VMobject, hex_value: str, px: float, opacity: float = 1.0) -> VMobject:
    mob.set_fill(opacity=0)
    mob.set_stroke(color(hex_value), width=stroke(px), opacity=opacity)
    mob.cap_style = CapStyleType.ROUND
    mob.joint_type = LineJointType.ROUND
    return mob


def dotted(mob: VMobject, hex_value: str, px: float, gap_factor: float = 2.4) -> VMobject:
    """Round dots along a path: very short dashes with round caps."""
    arc = mob.get_arc_length() * UNIT
    count = max(3, int(arc / (px * gap_factor)) + 1)
    dots = DashedVMobject(mob, num_dashes=count, dashed_ratio=0.02)
    for dash in dots.submobjects:
        style_stroke(dash, hex_value, px)
    return dots


def dashed(mob: VMobject, hex_value: str, px: float, dash_px: float) -> VMobject:
    arc = mob.get_arc_length() * UNIT
    count = max(2, int(arc / dash_px))
    dashes = DashedVMobject(mob, num_dashes=count, dashed_ratio=0.55)
    for dash in dashes.submobjects:
        style_stroke(dash, hex_value, px)
        dash.cap_style = CapStyleType.BUTT
    return dashes
