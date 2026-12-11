"""Brand scene templates (Manim CE), 1920x1080 at 30 fps.

Each template turns plain data into one scene with exactly one purposeful animation: a
route drawing from its origin to its target (brand README, "Motion"), timed by the
``motion.duration.route`` token and eased with ``motion.easing.standard``. Everything else
is static, nothing loops, and there is no randomness, so a scene renders identically twice.

Layout: 144 px side margins, the top band (to 216 px) for chrome and headings, and the
bottom 160 px kept free of text on every scene but the end card, so player subtitles never
cover content. Text steps down a ladder of token sizes to fit; :func:`compose` checks the safe
area and raises :class:`~onebe_media.video.canvas.LayoutError` instead of clipping.
"""

from __future__ import annotations

import math
import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np
from manim import Create, MarkupText, Scene, VGroup, VMobject

from onebe_media import fonts, logo
from onebe_media.models import (
    BulletPoints,
    CalloutVisual,
    ChartVisual,
    ComparisonVisual,
    DiagramVisual,
    EndCard,
    SceneSpec,
    TacticalMap,
    TitleCard,
)
from onebe_media.theme import Theme, TypeStyle, cubic_bezier, theme
from onebe_media.video import canvas as cv
from onebe_media.video.canvas import TextBlock
from onebe_media.video.diagram import LEGEND_TEXT, Board, build_map, legend_swatch, target

MARGIN = 144.0
CHROME_BASELINE = 104.0
LEAD_FRAMES = 15  # the still frame before the route draws (0.5 s)
VIDEO_BOARD = Board(MARGIN, 232.0, 1216.0, 684.0)
SAFE_BOTTOM = cv.HEIGHT - 160.0  # the bottom 160 px carry no text: player subtitles go there


@dataclass
class Composition:
    static: VGroup
    route: VMobject | None
    foreground: VGroup


def _chrome(spec: SceneSpec, t: Theme) -> VGroup:
    group = VGroup()
    if spec.lesson_label:
        style, lines = cv.fit_style(
            spec.lesson_label,
            [(t.video_type("small").weighted(500), 1), (t.video_type("caption"), 1)],
            cv.WIDTH - 2 * MARGIN,
            "lesson label",
        )
        group.add(cv.text_line(lines[0], style, t.color("muted"), MARGIN, CHROME_BASELINE))
    return group


def _logo_shapes(
    variant: str, layout: str, x: float, y: float, height: float, include_letters: bool = True
) -> tuple[VGroup, VMobject | None]:
    """The lockup from the generated SVG, placed with its top left at (x, y)."""
    lock = logo.lockup(layout, variant)  # type: ignore[arg-type]
    k = height / lock.height

    def p(pt: tuple[float, float]) -> tuple[float, float]:
        return (x + pt[0] * k, y + pt[1] * k)

    group = VGroup()
    route: VMobject | None = None
    for shape in lock.shapes:
        if shape.role == "letter" and not include_letters:
            continue
        if shape.kind == "circle":
            if shape.fill and not shape.stroke:
                group.add(cv.disc(p(shape.center), shape.radius * k, shape.fill))
            else:
                group.add(
                    cv.ring(
                        p(shape.center),
                        shape.radius * k,
                        shape.stroke or "",
                        shape.stroke_width * k,
                    )
                )
            continue
        mob = VMobject()
        start = None
        for seg in shape.segments:
            if seg[0] == "M":
                start = np.array(cv.pos(*p(seg[1])))
                mob.start_new_path(start)
            elif seg[0] == "L":
                mob.add_line_to(np.array(cv.pos(*p(seg[1]))))
            elif seg[0] == "C":
                mob.add_cubic_bezier_curve_to(*(np.array(cv.pos(*p(q))) for q in seg[1:]))
            elif start is not None:
                mob.close_path()
        if shape.role == "route":
            cv.style_stroke(mob, shape.stroke or "", shape.stroke_width * k)
            route = mob
        else:
            mob.set_fill(cv.color(shape.fill or ""), opacity=1).set_stroke(width=0)
            group.add(mob)
    return group, route


def _visual[V](spec: SceneSpec, kind: type[V]) -> V:
    if not isinstance(spec.visual, kind):
        raise TypeError(f"{spec.template} needs a {kind.__name__}")
    return spec.visual


def title_card(spec: SceneSpec, t: Theme) -> Composition:
    data = _visual(spec, TitleCard)
    static = VGroup()
    # Right: a route-green board with a faint grid and the mark's route, drawn large.
    panel_x = 1248.0
    static.add(cv.rect(panel_x, 0, cv.WIDTH - panel_x, cv.HEIGHT, t.color("route")))
    _panel_grid(static, panel_x, cv.WIDTH, t)
    mark, route = _logo_shapes("white", "horizontal", 1350, 330, 420, include_letters=False)
    static.add(mark)

    # Left: lockup, eyebrow, title and subtitle on the board.
    lockup, lockup_route = _logo_shapes("full", "horizontal", MARGIN, 88, 44)
    static.add(lockup)
    if lockup_route is not None:
        static.add(lockup_route)

    text_width = panel_x - MARGIN - 112
    style, lines = cv.fit_style(
        data.title,
        [
            (t.video_type("display"), 3),
            (t.video_type("heading-1"), 3),
            (t.video_type("heading-2"), 4),
            (t.video_type("heading-3"), 4),
        ],
        text_width,
        "title",
    )
    sub_style = t.video_type("body").scaled(1.125).weighted(400)
    sub_lines: list[str] = []
    sub_width = 860.0  # a comfortable measure; long subtitles use the title's full width
    if data.subtitle:
        try:
            sub_style, sub_lines = cv.fit_style(data.subtitle, [(sub_style, 3)], sub_width)
        except cv.LayoutError:
            sub_width = text_width
            sub_style, sub_lines = cv.fit_style(
                data.subtitle,
                [(t.video_type("body").weighted(400), 4), (t.video_type("small").weighted(400), 5)],
                sub_width,
                "subtitle",
            )
    eyebrow = t.video_type("heading-3").weighted(600)
    eyebrow_lines = cv.wrap(spec.lesson_label, eyebrow, text_width) if spec.lesson_label else []
    block = (
        (len(eyebrow_lines) * eyebrow.line_height + 24 if eyebrow_lines else 0)
        + len(lines) * style.line_height
        + (32 + len(sub_lines) * sub_style.line_height if sub_lines else 0)
    )
    # Centred on the frame's optical centre, but never above the lockup or into the band.
    top = min(max(560 - block / 2, 180.0), SAFE_BOTTOM - block)
    y = top
    if eyebrow_lines:
        static.add(
            cv.text_block(
                eyebrow_lines,
                eyebrow,
                t.color("route"),
                MARGIN,
                cv.first_baseline(y, eyebrow),
                text_width,
            ).group
        )
        y += len(eyebrow_lines) * eyebrow.line_height + 24
    title = cv.text_block(
        lines, style, t.color("ink"), MARGIN, cv.first_baseline(y, style), text_width
    )
    static.add(title.group)
    y += len(lines) * style.line_height + 32
    if sub_lines:
        static.add(
            cv.text_block(
                sub_lines,
                sub_style,
                t.color("muted"),
                MARGIN,
                cv.first_baseline(y, sub_style),
                sub_width,
            ).group
        )
    return Composition(static, route, VGroup())


def _panel_grid(group: VGroup, x0: float, x1: float, t: Theme) -> None:
    """The faint 96 px grid used on route-green panels."""
    step = 96.0
    x = x0 + step
    while x < x1 - 1:
        group.add(cv.line((x, 0), (x, cv.HEIGHT), t.color("surface"), 2, opacity=0.12))
        x += step
    for j in range(1, 12):
        y = j * step - 36
        group.add(cv.line((x0, y), (x1, y), t.color("surface"), 2, opacity=0.12))


HEADING_TOP = 232.0
SPLIT_TEXT_X = 912.0  # list column in the split layout (heading left, list right)
STACK_TOP = 136.0  # heading top in the stacked layout (heading above a full-width list)
# (items, characters per item) that the objectives and key-points scenes are tested to fit
# with a 100-character heading, in capitals (tests/test_video_layout.py). The contract allows
# up to 6 items of 120 characters: longer lists raise LayoutError rather than clipping.
LIST_TESTED_MAXIMUMS = ((6, 75), (5, 120))


@dataclass(frozen=True)
class ListFit:
    style: TypeStyle
    lines: list[list[str]]
    heights: list[float]  # each item's row height, including its padding
    gap: float

    @property
    def total(self) -> float:
        return sum(self.heights) + self.gap * (len(self.heights) - 1)


def _fit_list(
    texts: Sequence[str],
    ladder: Sequence[tuple[TypeStyle, float]],
    width: float,
    available: float,
    row: Callable[[TypeStyle, int], float],
) -> ListFit | None:
    """The first ``(style, gap)`` step whose rows fit ``available`` px, or None."""
    for style, gap in ladder:
        lines = [cv.wrap(text, style, width) for text in texts]
        if not all(cv.fits(ls, style, width) for ls in lines):
            continue
        fit = ListFit(style, lines, [row(style, len(ls)) for ls in lines], gap)
        if fit.total <= available:
            return fit
    return None


def _heading_split(heading: str, t: Theme) -> tuple[TypeStyle, list[str]] | None:
    """Heading in the 560 px left column, or None if it needs the stacked layout."""
    try:
        return cv.fit_style(
            heading,
            [(t.video_type("heading-1"), 3), (t.video_type("heading-2"), 4)],
            560,
            "heading",
        )
    except cv.LayoutError:
        return None


def _list_scene_layout(
    spec: SceneSpec,
    data: BulletPoints,
    t: Theme,
    split_ladder: Sequence[tuple[TypeStyle, float]],
    stack_ladder: Sequence[tuple[TypeStyle, float]],
    stack_indent: float,
    row: Callable[[TypeStyle, int], float],
    stack_reserve: float,
) -> tuple[bool, TextBlock, ListFit, float]:
    """Pick the split layout if everything fits, else the stacked one, else raise.

    Returns (split, heading block, list fit, list top).
    """
    texts = [item.text for item in data.items]
    split_heading = _heading_split(data.heading, t)
    if split_heading is not None:
        fit = _fit_list(texts, split_ladder, 1776.0 - SPLIT_TEXT_X, SAFE_BOTTOM - HEADING_TOP, row)
        if fit is not None:
            style, lines = split_heading
            block = cv.text_block(
                lines, style, t.color("ink"), MARGIN, cv.first_baseline(HEADING_TOP, style), 560
            )
            return True, block, fit, HEADING_TOP
    width = cv.WIDTH - 2 * MARGIN
    list_width = 1776.0 - MARGIN - stack_indent
    for style in (t.video_type("heading-2"), t.video_type("heading-3")):
        lines = cv.wrap(data.heading, style, width)
        if len(lines) > 2 or not cv.fits(lines, style, width):
            continue
        top = STACK_TOP + len(lines) * style.line_height + stack_reserve
        stacked = _fit_list(texts, stack_ladder, list_width, SAFE_BOTTOM - top, row)
        if stacked is not None:
            block = cv.text_block(
                lines, style, t.color("ink"), MARGIN, cv.first_baseline(STACK_TOP, style), width
            )
            return False, block, stacked, top
    raise cv.LayoutError(
        f"{spec.template} {spec.id!r}: the heading and {len(texts)} items do not fit above the "
        "subtitle band at any type size; shorten them or split the items across scenes"
    )


def objectives(spec: SceneSpec, t: Theme) -> Composition:
    data = _visual(spec, BulletPoints)
    static = VGroup(_chrome(spec, t))
    count = len(data.items)
    _, _, cap = fonts.vertical_metrics()

    def row(style: TypeStyle, n: int) -> float:
        return n * style.line_height

    split, heading, fit, top = _list_scene_layout(
        spec,
        data,
        t,
        [
            (t.video_type("heading-3").weighted(500), 48.0),
            (t.video_type("body").weighted(500), 36.0),
            (t.video_type("small").weighted(500), 24.0),
        ],
        [(t.video_type("body").weighted(500), 28.0), (t.video_type("small").weighted(500), 20.0)],
        60.0,
        row,
        40.0,
    )
    static.add(heading.group)
    if split:
        meta = t.video_type("body").weighted(450)
        static.add(
            cv.text_line(
                f"{count} objective{'s' if count != 1 else ''}",
                meta,
                t.color("muted"),
                MARGIN,
                heading.last_baseline + 72,
            )
        )
        node_x, text_x = 852.0, SPLIT_TEXT_X
        # The list's first line shares the heading's first baseline.
        y = heading.first_baseline - cv.first_baseline(0, fit.style)
    else:
        node_x, text_x = MARGIN + 13, MARGIN + 60
        y = top
    text_w = 1776.0 - text_x

    # The objectives as stops on one route, ending at the target.
    nodes: list[tuple[float, float]] = []
    labels = VGroup()
    for lines, h in zip(fit.lines, fit.heights, strict=True):
        base = cv.first_baseline(y, fit.style)
        labels.add(cv.text_block(lines, fit.style, t.color("ink"), text_x, base, text_w).group)
        nodes.append((node_x, base - cap * fit.style.size / 2))
        y += h + fit.gap
    static.add(labels)
    static.add(cv.line(nodes[0], nodes[-1], t.color("grid"), 6))
    route = (
        cv.style_stroke(cv.rounded_polyline([nodes[0], nodes[-1]], 0), t.color("route"), 6)
        if count > 1
        else None
    )
    foreground = VGroup()
    for index, node in enumerate(nodes):
        if index == count - 1:
            foreground.add(*target(node, 0.9, t))
        elif index == 0:
            foreground.add(cv.disc(node, 13, t.color("route")))
        else:
            foreground.add(cv.ring(node, 11, t.color("route"), 5, fill=t.color("board")))
    return Composition(static, route, foreground)


def key_points(spec: SceneSpec, t: Theme) -> Composition:
    data = _visual(spec, BulletPoints)
    static = VGroup(_chrome(spec, t))
    large, medium, small = (
        t.video_type("heading-3").weighted(450),
        t.video_type("body").weighted(450),
        t.video_type("small").weighted(450),
    )
    # Row padding and numeral style by item size: numerals step down with the items.
    pads = {large.size: 36.0, medium.size: 20.0, small.size: 12.0}

    def numeral(style: TypeStyle) -> TypeStyle:
        return t.video_type("heading-2" if style.size >= large.size else "heading-3")

    def row(style: TypeStyle, n: int) -> float:
        lines_h = n * style.line_height
        return float(max(lines_h, numeral(style).line_height) + 2 * pads[style.size])

    split, heading, fit, top = _list_scene_layout(
        spec,
        data,
        t,
        [(large, 0.0), (medium, 0.0), (small, 0.0)],
        [(medium, 0.0), (small, 0.0)],
        80.0,
        row,
        72.0,
    )
    num_style = numeral(fit.style)
    static.add(heading.group)
    pad = pads[fit.style.size]
    # A short route under the heading: the scene's one animation.
    y = heading.last_baseline + (64 if split else 44)
    origin, end = (MARGIN + 13, y), (MARGIN + 196, y)
    route = cv.style_stroke(cv.rounded_polyline([origin, end], 0), t.color("route"), 6)
    foreground = VGroup(cv.disc(origin, 13, t.color("route")), *target(end, 0.9, t))

    if split:
        num_x, text_x, rule_x = 800.0, SPLIT_TEXT_X, 800.0
        yy = heading.first_baseline - cv.first_baseline(pad, fit.style)
    else:
        num_x, text_x, rule_x = MARGIN, MARGIN + 80, MARGIN
        yy = top
    text_w = 1776.0 - text_x
    for index, (lines, h) in enumerate(zip(fit.lines, fit.heights, strict=True)):
        if index:
            static.add(cv.line((rule_x, yy), (1776, yy), t.color("grid"), 2))
        base = cv.first_baseline(yy + pad, fit.style)
        static.add(cv.text_line(str(index + 1), num_style, t.color("route"), num_x, base))
        static.add(cv.text_block(lines, fit.style, t.color("ink"), text_x, base, text_w).group)
        yy += h
    return Composition(static, route, foreground)


def tactical_map(spec: SceneSpec, t: Theme) -> Composition:
    data = _visual(spec, TacticalMap)
    static = VGroup(_chrome(spec, t))
    title_style, title_lines = cv.fit_style(
        data.title or "Schematic",
        [
            (t.video_type("heading-2"), 1),
            (t.video_type("heading-3"), 1),
            (t.video_type("heading-3"), 2),
        ],
        cv.WIDTH - 2 * MARGIN,
        "map title",
    )
    board = VIDEO_BOARD
    if len(title_lines) == 2:
        # A two-line title moves the board down and scales it, keeping 16:9.
        first = 186.0 - title_style.line_height / 2
        static.add(
            cv.text_block(
                title_lines, title_style, t.color("ink"), MARGIN, first, cv.WIDTH - 2 * MARGIN
            ).group
        )
        top = first + title_style.line_height + 46
        bottom = VIDEO_BOARD.y + VIDEO_BOARD.h
        board = Board(MARGIN, top, (bottom - top) * 16 / 9, bottom - top)
    else:
        static.add(cv.text_line(title_lines[0], title_style, t.color("ink"), MARGIN, 186))
    drawing = build_map(data, board, t)
    static.add(drawing.background)

    # Legend column, aligned to the board's top.
    lx = board.x + board.w + 64
    small = t.video_type("small")
    static.add(cv.text_line("Key", small.weighted(650), t.color("muted"), lx, board.y + 30))
    y = board.y + 96
    for kind in drawing.legend:
        static.add(legend_swatch(kind, (lx + 22, y - 10), t))
        static.add(cv.text_line(LEGEND_TEXT[kind], small.weighted(500), t.color("ink"), lx + 64, y))
        y += 60
    note = t.video_type("caption")
    static.add(
        cv.text_block(
            "Original schematic, not a real map layout.",
            note,
            t.color("muted"),
            lx,
            board.y + board.h - note.line_height,
            1776 - lx,
        ).group
    )
    return Composition(static, drawing.route, drawing.foreground)


def end_card(spec: SceneSpec, t: Theme) -> Composition:
    """The closing card on route green (brand: the main dark presentation), with the
    reversed lockup (white, amber target)."""
    data = _visual(spec, EndCard)
    static = VGroup(cv.rect(0, 0, cv.WIDTH, cv.HEIGHT, t.color("route")))
    _panel_grid(static, 0, cv.WIDTH, t)
    centre = cv.WIDTH / 2
    width = cv.WIDTH - 2 * MARGIN
    heading, heading_lines = cv.fit_style(
        data.heading,
        [(t.video_type("heading-2"), 1), (t.video_type("heading-2"), 2)],
        width,
        "end card heading",
    )
    body = t.video_type("body").weighted(450)
    next_lines = (
        cv.fit_style(data.next_up, [(body, 2)], width, "next up")[1] if data.next_up else []
    )
    note = t.video_type("caption")
    notice_lines = cv.wrap(data.notice, note, 1280) if data.notice else []
    # The notice sits at the foot of the card, above a rule; the rest is centred above it.
    last = 1000.0
    notice_first = last - (len(notice_lines) - 1) * note.line_height
    rule_y = notice_first - 64 if notice_lines else cv.HEIGHT - 80
    text_h = len(heading_lines) * heading.line_height + (
        16 + len(next_lines) * body.line_height if next_lines else 0
    )
    space = rule_y - 48 - 96  # 96 px top margin, 48 px above the rule
    logo_h = min(250.0, space - 64 - text_h)
    if logo_h < 140:
        raise cv.LayoutError(
            f"end card {spec.id!r}: heading, next-up line and notice do not fit; shorten them"
        )
    block = logo_h + 64 + text_h
    top = 96 + (space - block) / 2
    lock = logo.lockup("stacked", "white")
    logo_w = lock.width * logo_h / lock.height
    shapes, route = _logo_shapes("white", "stacked", centre - logo_w / 2, top, logo_h)
    static.add(shapes)
    y = top + logo_h + 64
    static.add(
        cv.text_block(
            heading_lines,
            heading,
            t.color("surface"),
            centre,
            cv.first_baseline(y, heading),
            width,
            align="center",
        ).group
    )
    y += len(heading_lines) * heading.line_height + 16
    if next_lines:
        static.add(
            cv.text_block(
                next_lines,
                body,
                t.color("route_tint"),
                centre,
                cv.first_baseline(y, body),
                width,
                align="center",
            ).group
        )
    if notice_lines:
        static.add(
            cv.line(
                (MARGIN, rule_y), (cv.WIDTH - MARGIN, rule_y), t.color("surface"), 2, opacity=0.3
            )
        )
        static.add(
            cv.text_block(
                notice_lines,
                note,
                t.color("route_tint"),
                centre,
                notice_first,
                1280,
                align="center",
            ).group
        )
    return Composition(static, route, VGroup())


def text_boxes(comp: Composition) -> list[tuple[str, float, float, float, float]]:
    """(text, left, top, right, bottom) in px of every text line in a composition."""
    boxes: list[tuple[str, float, float, float, float]] = []
    for mob in [*comp.static.get_family(), *comp.foreground.get_family()]:
        if not isinstance(mob, MarkupText) or not mob.submobjects:
            continue
        left, bottom, _ = mob.get_corner(np.array([-1.0, -1.0, 0.0]))
        right, top, _ = mob.get_corner(np.array([1.0, 1.0, 0.0]))
        boxes.append(
            (
                re.sub(r"<[^>]+>", "", str(mob.original_text)),
                float(left) * cv.UNIT + cv.WIDTH / 2,
                cv.HEIGHT / 2 - float(top) * cv.UNIT,
                float(right) * cv.UNIT + cv.WIDTH / 2,
                cv.HEIGHT / 2 - float(bottom) * cv.UNIT,
            )
        )
    return boxes


def check_safe_area(spec: SceneSpec, comp: Composition) -> None:
    """Raise :class:`LayoutError` if any text leaves the frame's margins, enters the
    subtitle band (all scenes but the end card) or overlaps other text."""
    boxes = text_boxes(comp)
    floor = cv.HEIGHT - 40 if spec.template == "end_card" else SAFE_BOTTOM
    for index, (text, left, top, right, bottom) in enumerate(boxes):
        if left < MARGIN - 4 or right > cv.WIDTH - MARGIN + 4 or top < 40 or bottom > floor + 1:
            raise cv.LayoutError(
                f"{spec.template} {spec.id!r}: {text[:40]!r} leaves the safe area "
                f"({left:.0f}, {top:.0f}, {right:.0f}, {bottom:.0f})"
            )
        for other in boxes[index + 1 :]:
            if (
                left < other[3] - 1
                and other[1] < right - 1
                and top < other[4] - 1
                and (other[2] < bottom - 1)
            ):
                raise cv.LayoutError(
                    f"{spec.template} {spec.id!r}: {text[:40]!r} overlaps {other[0][:40]!r}"
                )


def _scene_heading(spec: SceneSpec, title_text: str, t: Theme) -> tuple[VGroup, float]:
    """Render standard top chrome + 1-2 line scene heading, returning ``(group, body_top)``."""
    group = VGroup(_chrome(spec, t))
    style, lines = cv.fit_style(
        title_text,
        [(t.video_type("heading-2"), 1), (t.video_type("heading-3"), 2)],
        cv.WIDTH - 2 * MARGIN,
        "scene title",
    )
    first = 166.0 if len(lines) == 1 else 154.0
    block = cv.text_block(lines, style, t.color("ink"), MARGIN, first, cv.WIDTH - 2 * MARGIN)
    group.add(block.group)
    body_top = max(238.0, block.last_baseline + style.size * 0.45 + 24.0)
    return group, body_top


def diagram(spec: SceneSpec, t: Theme) -> Composition:
    data = _visual(spec, DiagramVisual)
    static, body_top = _scene_heading(spec, data.title or "Concept diagram", t)
    board_x, board_y = MARGIN, body_top
    board_w, board_h = cv.WIDTH - 2 * MARGIN, SAFE_BOTTOM - 28.0 - body_top
    static.add(
        cv.rect(
            board_x,
            board_y,
            board_w,
            board_h,
            t.color("surface"),
            radius=16,
            stroke_hex=t.color("grid"),
            stroke_px=2,
        )
    )

    nodes = data.nodes
    n = len(nodes)
    centers: dict[str, tuple[float, float]] = {}
    pad_y = 64.0
    inner_h = board_h - 2 * pad_y

    if n == 1:
        centers[nodes[0].id] = (board_x + board_w / 2, board_y + board_h / 2)
        eff_cols, eff_rows = 1, 1
    elif data.layout == "cycle":
        cx, cy = board_x + board_w / 2, board_y + board_h / 2
        rx, ry = board_w * 0.41, board_h * 0.40
        for idx, node in enumerate(nodes):
            angle = -math.pi / 2 + 2 * math.pi * idx / n
            centers[node.id] = (cx + rx * math.cos(angle), cy + ry * math.sin(angle))
        eff_cols = max(3, min(6, math.ceil(n / 2)))
        eff_rows = max(2, math.ceil(n / 2))
    elif data.layout == "radial":
        cx, cy = board_x + board_w / 2, board_y + board_h / 2
        centers[nodes[0].id] = (cx, cy)
        ring_n = max(1, n - 1)
        rx, ry = board_w * 0.41, board_h * 0.40
        for idx, node in enumerate(nodes[1:]):
            angle = -math.pi / 2 + 2 * math.pi * idx / ring_n
            centers[node.id] = (cx + rx * math.cos(angle), cy + ry * math.sin(angle))
        eff_cols = max(3, min(6, math.ceil(n / 2)))
        eff_rows = max(2, math.ceil(n / 2))
    elif data.layout == "tree":
        incoming = {edge.to for edge in data.edges}
        roots = [node.id for node in nodes if node.id not in incoming] or [nodes[0].id]
        levels: dict[str, int] = {r: 0 for r in roots}
        queue = list(roots)
        while queue:
            cur = queue.pop(0)
            for edge in data.edges:
                if edge.from_id == cur and edge.to not in levels:
                    levels[edge.to] = levels[cur] + 1
                    queue.append(edge.to)
        for node in nodes:
            levels.setdefault(node.id, 0)
        max_lvl = max(levels.values(), default=0)
        tiers: dict[int, list[str]] = {}
        for node in nodes:
            tiers.setdefault(levels[node.id], []).append(node.id)
        if max_lvl >= 5:
            half = math.ceil((max_lvl + 1) / 2)
            for lvl, ids in tiers.items():
                col_half = lvl // half
                row_in_half = lvl % half
                band_x = board_x + col_half * (board_w / 2)
                yy = board_y + board_h * (row_in_half + 1) / (half + 1)
                for idx, nid in enumerate(ids):
                    xx = band_x + (board_w / 2) * (idx + 1) / (len(ids) + 1)
                    centers[nid] = (xx, yy)
            eff_cols = 2 * max((len(ids) for ids in tiers.values()), default=1)
            eff_rows = half
        else:
            for lvl, ids in tiers.items():
                yy = (
                    board_y + board_h / 2
                    if max_lvl == 0
                    else board_y + pad_y + inner_h * (0.12 + 0.76 * lvl / max_lvl)
                )
                for idx, nid in enumerate(ids):
                    xx = board_x + board_w * (idx + 1) / (len(ids) + 1)
                    centers[nid] = (xx, yy)
            eff_cols = max((len(ids) for ids in tiers.values()), default=1)
            eff_rows = max(1, len(tiers))
    elif data.layout == "flow_tb":
        cols = 1 if n <= 4 else 2
        rows = math.ceil(n / cols)
        for idx, node in enumerate(nodes):
            col = idx // rows
            row = idx % rows
            xx = board_x + board_w * (col + 1) / (cols + 1)
            yy = board_y + board_h * (row + 1) / (rows + 1)
            centers[node.id] = (xx, yy)
        eff_cols, eff_rows = cols, rows
    else:  # flow_lr
        cols = n if n <= 4 else math.ceil(n / 2)
        rows = math.ceil(n / cols)
        for idx, node in enumerate(nodes):
            row = idx // cols
            col = idx % cols
            xx = board_x + board_w * (col + 1) / (cols + 1)
            yy = board_y + board_h * (row + 1) / (rows + 1)
            centers[node.id] = (xx, yy)
        eff_cols, eff_rows = cols, rows

    col_step = board_w / (eff_cols + 1)
    row_step = board_h / (eff_rows + 1)
    node_w = min(260.0 if n <= 6 else 200.0, max(124.0, col_step - 28.0))
    node_h = min(116.0 if n <= 6 else 76.0, max(54.0, row_step - 20.0))

    if data.layout in {"cycle", "radial"} and n > 2:
        pts_list = list(centers.values())
        min_dx = min(
            (
                abs(a[0] - b[0])
                for idx_a, a in enumerate(pts_list)
                for b in pts_list[idx_a + 1 :]
                if abs(a[1] - b[1]) < node_h + 16.0
            ),
            default=node_w + 32.0,
        )
        node_w = min(node_w, max(112.0, min_dx - 20.0))

    # Reject any remaining overlapping node boxes deterministically rather than clipping.
    center_items = list(centers.items())
    for idx_a, (id_a, (ax, ay)) in enumerate(center_items):
        for id_b, (bx, by) in center_items[idx_a + 1 :]:
            if abs(ax - bx) < node_w - 1.0 and abs(ay - by) < node_h - 1.0:
                raise cv.LayoutError(
                    f"diagram {spec.id!r}: nodes {id_a!r} and {id_b!r} overlap in {data.layout}"
                )

    # Draw edges beneath nodes; primary edge (index 0) is the scene's route animation.
    route: VMobject | None = None
    foreground = VGroup()
    edge_label_ladder = [
        (t.video_type("caption").weighted(600), 2),
        (t.video_type("caption").scaled(0.82).weighted(600), 2),
    ]
    for idx, edge in enumerate(data.edges):
        if edge.from_id not in centers or edge.to not in centers:
            continue
        p0, p1 = centers[edge.from_id], centers[edge.to]
        if idx == 0:
            route = cv.style_stroke(cv.rounded_polyline([p0, p1], 0), t.color("route"), 6)
        else:
            static.add(cv.line(p0, p1, t.color("muted"), 3.5))
        if edge.label:
            mx, my = (p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2 - 18.0
            lbl_style, lbl_lines = cv.fit_style(edge.label, edge_label_ladder, 156.0, "edge label")
            lbl_h = len(lbl_lines) * lbl_style.line_height
            too_close = any(
                abs(mx - cx) < (node_w / 2 + 80.0) and abs(my - cy) < (node_h / 2 + lbl_h / 2 + 8.0)
                for cx, cy in centers.values()
            )
            if not too_close:
                static.add(
                    cv.text_block(
                        lbl_lines,
                        lbl_style,
                        t.color("route"),
                        mx,
                        cv.first_baseline(my - lbl_h / 2, lbl_style),
                        156.0,
                        align="center",
                    ).group
                )

    tone_palette = [
        (t.color("route_tint"), t.color("route")),
        (t.color("board"), t.color("teal")),
        (t.color("warning_tint"), t.color("marker")),
        (t.color("board"), t.color("grid")),
    ]
    label_ladders = [
        (t.video_type("small").weighted(600), 2),
        (t.video_type("caption").weighted(600), 2),
        (t.video_type("caption").scaled(0.82).weighted(600), 3),
    ]
    for idx, node in enumerate(nodes):
        cx, cy = centers[node.id]
        fill, stroke = tone_palette[0] if idx == 0 else tone_palette[1 + (idx - 1) % 3]
        static.add(
            cv.rect(
                cx - node_w / 2,
                cy - node_h / 2,
                node_w,
                node_h,
                fill,
                radius=12,
                stroke_hex=stroke,
                stroke_px=3,
            )
        )
        style, lines = cv.fit_style(node.label, label_ladders, node_w - 28.0, "node label")
        block_h = len(lines) * style.line_height
        top = cy - block_h / 2
        static.add(
            cv.text_block(
                lines,
                style,
                t.color("ink"),
                cx,
                cv.first_baseline(top, style),
                node_w - 28.0,
                align="center",
            ).group
        )

    if route is None:
        origin, end = (MARGIN + 24.0, body_top - 14.0), (MARGIN + 210.0, body_top - 14.0)
        route = cv.style_stroke(cv.rounded_polyline([origin, end], 0), t.color("route"), 6)
        foreground.add(cv.disc(origin, 10, t.color("route")), *target(end, 0.75, t))
    return Composition(static, route, foreground)


def chart(spec: SceneSpec, t: Theme) -> Composition:
    data = _visual(spec, ChartVisual)
    static, body_top = _scene_heading(spec, data.title or "Performance breakdown", t)
    card_x, card_y = MARGIN, body_top
    card_w, card_h = cv.WIDTH - 2 * MARGIN, SAFE_BOTTOM - 28.0 - body_top
    static.add(
        cv.rect(
            card_x,
            card_y,
            card_w,
            card_h,
            t.color("surface"),
            radius=16,
            stroke_hex=t.color("grid"),
            stroke_px=2,
        )
    )

    series_colors = [t.color("route"), t.color("teal"), t.color("ember"), t.color("marker")]
    # Legend row at top of card
    legend_style = t.video_type("caption").weighted(600)
    if data.y_label:
        static.add(
            cv.text_line(data.y_label, legend_style, t.color("muted"), card_x + 40.0, card_y + 42.0)
        )
    lx = card_x + card_w - 40.0
    for idx, ser in reversed(list(enumerate(data.series))):
        col = series_colors[idx % len(series_colors)]
        lbl = ser.name[:24]
        w_est = len(lbl) * legend_style.size * 0.62 + 36.0
        lx -= w_est
        static.add(cv.rect(lx, card_y + 24.0, 18.0, 18.0, col, radius=4))
        static.add(cv.text_line(lbl, legend_style, t.color("ink"), lx + 26.0, card_y + 42.0))
        lx -= 28.0

    cats = (
        list(data.categories)
        if data.categories
        else [str(i + 1) for i in range(max(len(s.values) for s in data.series))]
    )
    plot_x = card_x + 120.0
    plot_y = card_y + 72.0
    plot_w = card_w - 176.0
    plot_h = card_h - (176.0 if data.x_label else 152.0)
    plot_bottom = plot_y + plot_h

    if data.chart_type == "stacked_bar":
        raw_max = max(
            (sum(max(0.0, s.values[i]) for s in data.series) for i in range(len(cats))),
            default=1.0,
        )
    else:
        raw_max = max((v for s in data.series for v in s.values), default=1.0)
    max_val = max(raw_max * 1.1, 1.0)

    # Horizontal gridlines & Y ticks
    tick_style = t.video_type("caption")
    for step in range(5):
        frac = step / 4
        gy = plot_bottom - frac * plot_h
        static.add(cv.line((plot_x, gy), (plot_x + plot_w, gy), t.color("grid"), 1.5))
        val_lbl = f"{max_val * frac:.0f}" if max_val >= 10 else f"{max_val * frac:.1f}"
        static.add(
            cv.text_line(
                val_lbl, tick_style, t.color("muted"), plot_x - 16.0, gy + 7.0, align="right"
            )
        )

    n_cats = len(cats)
    n_ser = len(data.series)
    group_w = plot_w / max(1, n_cats)
    route: VMobject | None = None
    foreground = VGroup()

    if data.chart_type == "line":
        for s_idx, ser in enumerate(data.series):
            col = series_colors[s_idx % len(series_colors)]
            pts = [
                (
                    plot_x + group_w * (i + 0.5),
                    plot_bottom - max(0.0, val) / max_val * plot_h,
                )
                for i, val in enumerate(ser.values[:n_cats])
            ]
            if len(pts) >= 2:
                if s_idx == 0:
                    route = cv.style_stroke(cv.rounded_polyline(pts, 10), col, 6)
                else:
                    static.add(cv.style_stroke(cv.rounded_polyline(pts, 10), col, 5))
            for pt in pts:
                foreground.add(cv.disc(pt, 8.0, col))
    elif data.chart_type == "stacked_bar":
        bar_w = min(84.0, group_w * 0.52)
        for i in range(n_cats):
            acc_y = plot_bottom
            bx = plot_x + group_w * (i + 0.5) - bar_w / 2
            for s_idx, ser in enumerate(data.series):
                if i >= len(ser.values):
                    continue
                col = series_colors[s_idx % len(series_colors)]
                h = max(2.0, max(0.0, ser.values[i]) / max_val * plot_h)
                acc_y -= h
                static.add(
                    cv.rect(
                        bx,
                        acc_y,
                        bar_w,
                        h,
                        col,
                        radius=4,
                        stroke_hex=t.color("surface"),
                        stroke_px=2,
                    )
                )
    else:  # bar
        bar_w = min(64.0, (group_w * 0.72) / max(1, n_ser))
        cluster_w = bar_w * n_ser + 8.0 * max(0, n_ser - 1)
        for i in range(n_cats):
            start_x = plot_x + group_w * (i + 0.5) - cluster_w / 2
            for s_idx, ser in enumerate(data.series):
                if i >= len(ser.values):
                    continue
                col = series_colors[s_idx % len(series_colors)]
                h = max(2.0, max(0.0, ser.values[i]) / max_val * plot_h)
                bx = start_x + s_idx * (bar_w + 8.0)
                static.add(cv.rect(bx, plot_bottom - h, bar_w, h, col, radius=6))

    # X axis category labels
    x_lbl_style = t.video_type("caption").weighted(600)
    x_lbl_ladder = [
        (x_lbl_style, 2),
        (x_lbl_style.scaled(0.84), 2),
    ]
    cat_box_w = max(72.0, group_w - 14.0)
    max_cat_lines = 1
    for i, label in enumerate(cats):
        cx = plot_x + group_w * (i + 0.5)
        cat_style, lines = cv.fit_style(label, x_lbl_ladder, cat_box_w, "chart category")
        max_cat_lines = max(max_cat_lines, len(lines))
        static.add(
            cv.text_block(
                lines,
                cat_style,
                t.color("ink"),
                cx,
                cv.first_baseline(plot_bottom + 14.0, cat_style),
                cat_box_w,
                align="center",
            ).group
        )
    if data.x_label:
        x_label_y = min(card_y + card_h - 14.0, plot_bottom + 38.0 + max_cat_lines * 26.0)
        static.add(
            cv.text_line(
                data.x_label,
                tick_style,
                t.color("muted"),
                plot_x + plot_w / 2,
                x_label_y,
                align="center",
            )
        )

    if route is None:
        route = cv.style_stroke(
            cv.rounded_polyline([(plot_x, plot_bottom), (plot_x + plot_w, plot_bottom)], 0),
            t.color("route"),
            5,
        )
    return Composition(static, route, foreground)


def comparison(spec: SceneSpec, t: Theme) -> Composition:
    data = _visual(spec, ComparisonVisual)
    static, body_top = _scene_heading(spec, data.title or "Comparison", t)

    origin, end = (MARGIN + 13, body_top), (cv.WIDTH - MARGIN - 18, body_top)
    route = cv.style_stroke(cv.rounded_polyline([origin, end], 0), t.color("route"), 5)
    foreground = VGroup(cv.disc(origin, 10, t.color("route")), *target(end, 0.8, t))

    card_top = body_top + 28.0
    card_h = SAFE_BOTTOM - 28.0 - card_top
    gap = 40.0
    card_w = (cv.WIDTH - 2 * MARGIN - gap) / 2
    tone_map = {
        "do": (t.color("success_tint"), t.color("success"), t.color("success")),
        "dont": (t.color("danger_tint"), t.color("danger"), t.color("danger")),
        "neutral": (t.color("surface"), t.color("grid"), t.color("ink")),
    }
    item_ladders = [
        (t.video_type("body"), 22.0),
        (t.video_type("small").weighted(500), 16.0),
        (t.video_type("caption").weighted(500), 12.0),
    ]
    pad_x = 40.0
    text_w = card_w - 2 * pad_x

    for idx, col in enumerate((data.left, data.right)):
        cx = MARGIN + idx * (card_w + gap)
        fill, stroke, hdr_color = tone_map[col.tone]
        static.add(
            cv.rect(cx, card_top, card_w, card_h, fill, radius=18, stroke_hex=stroke, stroke_px=3)
        )

        hdr_style, hdr_lines = cv.fit_style(
            col.heading,
            [(t.video_type("heading-3").weighted(700), 2), (t.video_type("body").weighted(700), 2)],
            text_w,
            "column heading",
        )
        hdr_block = cv.text_block(
            hdr_lines,
            hdr_style,
            hdr_color,
            cx + pad_x,
            cv.first_baseline(card_top + 32.0, hdr_style),
            text_w,
        )
        static.add(hdr_block.group)
        rule_y = card_top + 32.0 + len(hdr_lines) * hdr_style.line_height + 16.0
        static.add(
            cv.line((cx + pad_x, rule_y), (cx + card_w - pad_x, rule_y), stroke, 2, opacity=0.45)
        )

        items_top = rule_y + 24.0
        avail = card_top + card_h - 32.0 - items_top
        fit = _fit_list(
            col.points,
            item_ladders,
            text_w - 28.0,
            avail,
            lambda st, n_lines: n_lines * st.line_height,
        )
        if fit is None:
            raise cv.LayoutError(
                f"comparison {spec.id!r}: column {col.heading!r} items overflow card"
            )
        yy = items_top
        for lines, h in zip(fit.lines, fit.heights, strict=True):
            base = cv.first_baseline(yy, fit.style)
            static.add(cv.disc((cx + pad_x + 8.0, base - fit.style.size * 0.3), 5.0, hdr_color))
            static.add(
                cv.text_block(
                    lines, fit.style, t.color("ink"), cx + pad_x + 28.0, base, text_w - 28.0
                ).group
            )
            yy += h + fit.gap

    return Composition(static, route, foreground)


def callout(spec: SceneSpec, t: Theme) -> Composition:
    data = _visual(spec, CalloutVisual)
    static = VGroup(_chrome(spec, t))
    tone_cfg = {
        "tip": (t.color("route_tint"), t.color("route"), t.color("route_dark"), "TIP"),
        "warning": (t.color("warning_tint"), t.color("marker"), t.color("warning_text"), "WARNING"),
        "key_point": (t.color("info_tint"), t.color("info"), t.color("info"), "KEY POINT"),
    }
    fill, accent, badge_fg, badge_text = tone_cfg[data.tone]

    card_x, card_y = MARGIN, 210.0
    card_w, card_h = cv.WIDTH - 2 * MARGIN, SAFE_BOTTOM - 64.0 - card_y
    static.add(
        cv.rect(card_x, card_y, card_w, card_h, fill, radius=24, stroke_hex=accent, stroke_px=3)
    )
    static.add(cv.rect(card_x, card_y, 20.0, card_h, accent, radius=8))

    inner_x = card_x + 68.0
    inner_w = card_w - 116.0
    badge_style = t.video_type("caption").weighted(700)
    static.add(cv.text_line(badge_text, badge_style, badge_fg, inner_x, card_y + 68.0))

    route_y = card_y + 104.0
    origin, end = (inner_x + 12.0, route_y), (inner_x + 300.0, route_y)
    route = cv.style_stroke(cv.rounded_polyline([origin, end], 0), accent, 6)
    foreground = VGroup(cv.disc(origin, 11, accent), *target(end, 0.85, t))

    body_top = route_y + 40.0
    body_style, body_lines = cv.fit_style(
        data.text,
        [
            (t.video_type("heading-2"), 4),
            (t.video_type("heading-3"), 5),
            (t.video_type("body"), 6),
        ],
        inner_w,
        "callout text",
    )
    static.add(
        cv.text_block(
            body_lines,
            body_style,
            t.color("ink"),
            inner_x,
            cv.first_baseline(body_top, body_style),
            inner_w,
        ).group
    )
    return Composition(static, route, foreground)


def compose(spec: SceneSpec, t: Theme | None = None) -> Composition:
    """Lay out ``spec`` with its template and check the safe area (raises LayoutError)."""
    comp = TEMPLATES[spec.template](spec, t or theme())
    check_safe_area(spec, comp)
    return comp


TEMPLATES = {
    "title_card": title_card,
    "objectives": objectives,
    "key_points": key_points,
    "tactical_map": tactical_map,
    "end_card": end_card,
    "diagram": diagram,
    "chart": chart,
    "comparison": comparison,
    "callout": callout,
}


def _wait_time(frames: int) -> float:
    """Seconds that make Manim hold exactly ``frames`` frames (it truncates duration / dt)."""
    return (frames + 0.5) / cv.FPS


def _play_time(frames: int) -> float:
    """Seconds that make Manim animate exactly ``frames`` frames (np.arange rounds up)."""
    return (frames - 0.5) / cv.FPS


class BrandScene(Scene):  # type: ignore[misc]
    """Renders one :class:`SceneSpec`. ``still=True`` renders the final frame only."""

    def __init__(self, spec: SceneSpec, still: bool = False, **kwargs: Any) -> None:
        self.spec = spec
        self.still = still
        super().__init__(**kwargs)

    def construct(self) -> None:
        t = theme()
        comp = compose(self.spec, t)
        comp.static.z_index = 0
        comp.foreground.z_index = 2
        self.add(comp.static)
        total = round(self.spec.duration_s * cv.FPS)
        route_frames = round(t.durations["route"] * cv.FPS)
        if comp.route is None or self.still:
            if comp.route is not None:
                comp.route.z_index = 1
                self.add(comp.route)
            self.add(comp.foreground)
            if not self.still:
                self.wait(_wait_time(total))
            return
        comp.route.z_index = 1
        self.add(comp.foreground)
        self.wait(_wait_time(LEAD_FRAMES))
        self.play(
            Create(comp.route), run_time=_play_time(route_frames), rate_func=cubic_bezier(*t.easing)
        )
        self.wait(_wait_time(total - LEAD_FRAMES - route_frames))


class DiagramStill(Scene):  # type: ignore[misc]
    """The tactics board alone, filling the frame: the PNG used by slides and handouts."""

    def __init__(self, data: TacticalMap, **kwargs: Any) -> None:
        self.data = data
        super().__init__(**kwargs)

    def construct(self) -> None:
        t = theme()
        drawing = build_map(self.data, Board(0, 0, cv.WIDTH, cv.HEIGHT), t)
        drawing.foreground.z_index = 2
        self.add(drawing.background)
        if drawing.route is not None:
            drawing.route.z_index = 1
            self.add(drawing.route)
        self.add(drawing.foreground)


class LogoStill(Scene):  # type: ignore[misc]
    """A lockup or the mark alone, centred, for raster use (slides). Cropped by the caller."""

    def __init__(self, layout: str, variant: str, include_letters: bool, **kwargs: Any) -> None:
        self.layout, self.variant, self.include_letters = layout, variant, include_letters
        super().__init__(**kwargs)

    def construct(self) -> None:
        lock = logo.lockup(self.layout, self.variant)  # type: ignore[arg-type]
        height = 900.0
        width = lock.width * height / lock.height
        if width > 1800:
            height *= 1800 / width
            width = 1800
        shapes, route = _logo_shapes(
            self.variant,
            self.layout,
            (cv.WIDTH - width) / 2,
            (cv.HEIGHT - height) / 2,
            height,
            self.include_letters,
        )
        self.add(shapes)
        if route is not None:
            self.add(route)
