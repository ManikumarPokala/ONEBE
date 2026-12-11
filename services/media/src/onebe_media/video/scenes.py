"""Brand scene templates (Manim CE), 1920x1080 at 30 fps.

Each template turns plain data into one scene with exactly one purposeful animation: a
route drawing from its origin to its target (brand README, "Motion"), timed by the
``motion.duration.route`` token and eased with ``motion.easing.standard``. Everything else
is static, nothing loops, and there is no randomness, so a scene renders identically twice.

Layout: 144 px side margins, the top band (to 216 px) for chrome and headings, and the
bottom 160 px kept free of text on content scenes so player subtitles never cover content.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
from manim import Create, Scene, VGroup, VMobject

from onebe_media import fonts, logo
from onebe_media.models import BulletPoints, EndCard, SceneSpec, TacticalMap, TitleCard
from onebe_media.theme import Theme, cubic_bezier, theme
from onebe_media.video import canvas as cv
from onebe_media.video.diagram import LEGEND_TEXT, Board, build_map, legend_swatch, target

MARGIN = 144.0
CHROME_BASELINE = 104.0
LEAD_FRAMES = 15  # the still frame before the route draws (0.5 s)
VIDEO_BOARD = Board(MARGIN, 232.0, 1216.0, 684.0)


@dataclass
class Composition:
    static: VGroup
    route: VMobject | None
    foreground: VGroup


def _chrome(spec: SceneSpec, t: Theme) -> VGroup:
    group = VGroup()
    if spec.lesson_label:
        group.add(
            cv.text_line(
                spec.lesson_label,
                t.video_type("small").weighted(500),
                t.color("muted"),
                MARGIN,
                CHROME_BASELINE,
            )
        )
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
    step = 96.0
    for i in range(1, 7):
        x = panel_x + i * step
        static.add(cv.line((x, 0), (x, cv.HEIGHT), t.color("surface"), 2, opacity=0.12))
    for j in range(1, 12):
        y = j * step - 36
        static.add(cv.line((panel_x, y), (cv.WIDTH, y), t.color("surface"), 2, opacity=0.12))
    mark, route = _logo_shapes("white", "horizontal", 1350, 330, 420, include_letters=False)
    static.add(mark)

    # Left: lockup, eyebrow, title and subtitle on the board.
    lockup, lockup_route = _logo_shapes("full", "horizontal", MARGIN, 88, 44)
    static.add(lockup)
    if lockup_route is not None:
        static.add(lockup_route)

    text_width = panel_x - MARGIN - 112
    style, lines = cv.fit_style(
        data.title, [t.video_type("display"), t.video_type("heading-1")], text_width, 3
    )
    sub_style = t.video_type("body").scaled(1.125).weighted(400)
    sub_lines = cv.wrap(data.subtitle, sub_style, 860) if data.subtitle else []
    eyebrow = t.video_type("heading-3").weighted(600)
    block = (
        (eyebrow.line_height + 24 if spec.lesson_label else 0)
        + len(lines) * style.line_height
        + (32 + len(sub_lines) * sub_style.line_height)
    )
    top = 560 - block / 2
    y = top
    if spec.lesson_label:
        base = cv.first_baseline(y, eyebrow)
        static.add(cv.text_line(spec.lesson_label, eyebrow, t.color("route"), MARGIN, base))
        y += eyebrow.line_height + 24
    title = cv.text_block(
        lines, style, t.color("ink"), MARGIN, cv.first_baseline(y, style), text_width
    )
    static.add(title.group)
    y += len(lines) * style.line_height + 32
    if sub_lines:
        static.add(
            cv.text_block(
                sub_lines, sub_style, t.color("muted"), MARGIN, cv.first_baseline(y, sub_style), 860
            ).group
        )
    return Composition(static, route, VGroup())


HEADING_TOP = 232.0


def _left_heading(heading: str, t: Theme) -> tuple[VGroup, float, float]:
    """Heading in the left column. Returns (group, first baseline, last baseline)."""
    style, lines = cv.fit_style(
        heading, [t.video_type("heading-1"), t.video_type("heading-2")], 560, 3
    )
    block = cv.text_block(
        lines, style, t.color("ink"), MARGIN, cv.first_baseline(HEADING_TOP, style), 560
    )
    return block.group, block.first_baseline, block.last_baseline


def objectives(spec: SceneSpec, t: Theme) -> Composition:
    data = _visual(spec, BulletPoints)
    static = VGroup(_chrome(spec, t))
    heading, first, last = _left_heading(data.heading, t)
    static.add(heading)
    count = len(data.items)
    meta = t.video_type("body").weighted(450)
    static.add(
        cv.text_line(
            f"{count} objective{'s' if count != 1 else ''}",
            meta,
            t.color("muted"),
            MARGIN,
            last + 72,
        )
    )

    # Right: the objectives as stops on one route, ending at the target.
    node_x, text_x, text_w = 852.0, 912.0, 1776.0 - 912.0
    item_style = t.video_type("heading-3").weighted(500)
    wrapped = [cv.wrap(item.text, item_style, text_w) for item in data.items]
    gap = 48.0
    heights = [len(w) * item_style.line_height for w in wrapped]
    total = sum(heights) + gap * (count - 1)
    if total > 640:  # long lists step down to body size
        item_style = t.video_type("body").weighted(500)
        wrapped = [cv.wrap(item.text, item_style, text_w) for item in data.items]
        heights = [len(w) * item_style.line_height for w in wrapped]
        gap = 36.0
        total = sum(heights) + gap * (count - 1)
    # The list's first line shares the heading's first baseline.
    y = first - (cv.first_baseline(0, item_style))
    _, _, cap = fonts.vertical_metrics()
    nodes: list[tuple[float, float]] = []
    labels = VGroup()
    for lines, h in zip(wrapped, heights, strict=True):
        base = cv.first_baseline(y, item_style)
        labels.add(cv.text_block(lines, item_style, t.color("ink"), text_x, base, text_w).group)
        nodes.append((node_x, base - cap * item_style.size / 2))
        y += h + gap
    static.add(labels)
    track = cv.line(nodes[0], nodes[-1], t.color("grid"), 6)
    static.add(track)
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
    heading, first, last = _left_heading(data.heading, t)
    static.add(heading)
    # A short route under the heading: the scene's one animation.
    y = last + 64
    origin, end = (MARGIN + 13, y), (MARGIN + 196, y)
    route = cv.style_stroke(cv.rounded_polyline([origin, end], 0), t.color("route"), 6)
    foreground = VGroup(cv.disc(origin, 13, t.color("route")), *target(end, 0.9, t))

    num_style = t.video_type("heading-2")
    item_style = t.video_type("heading-3").weighted(450)
    text_x, text_w = 912.0, 1776.0 - 912.0
    wrapped = [cv.wrap(item.text, item_style, text_w) for item in data.items]
    pad = 36.0
    heights = [max(len(w) * item_style.line_height, num_style.line_height) for w in wrapped]
    total = sum(heights) + 2 * pad * len(heights)
    if total > 660:
        item_style = t.video_type("body").weighted(450)
        wrapped = [cv.wrap(item.text, item_style, text_w) for item in data.items]
        pad = 24.0
        heights = [max(len(w) * item_style.line_height, num_style.line_height) for w in wrapped]
        total = sum(heights) + 2 * pad * len(heights)
    yy = first - cv.first_baseline(pad, item_style)
    for index, (lines, h) in enumerate(zip(wrapped, heights, strict=True)):
        if index:
            static.add(cv.line((800, yy), (1776, yy), t.color("grid"), 2))
        base = cv.first_baseline(yy + pad, item_style)
        static.add(
            cv.text_line(
                str(index + 1),
                num_style,
                t.color("route"),
                800,
                base + (num_style.size - item_style.size) * 0.0,
            )
        )
        static.add(cv.text_block(lines, item_style, t.color("ink"), text_x, base, text_w).group)
        yy += h + 2 * pad
    return Composition(static, route, foreground)


def tactical_map(spec: SceneSpec, t: Theme) -> Composition:
    data = _visual(spec, TacticalMap)
    static = VGroup(_chrome(spec, t))
    title_style = t.video_type("heading-2")
    static.add(cv.text_line(data.title or "Schematic", title_style, t.color("ink"), MARGIN, 186))
    drawing = build_map(data, VIDEO_BOARD, t)
    static.add(drawing.background)

    # Legend column, aligned to the board's top.
    lx = VIDEO_BOARD.x + VIDEO_BOARD.w + 64
    small = t.video_type("small")
    static.add(cv.text_line("Key", small.weighted(650), t.color("muted"), lx, VIDEO_BOARD.y + 30))
    y = VIDEO_BOARD.y + 96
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
            VIDEO_BOARD.y + VIDEO_BOARD.h - note.line_height,
            1776 - lx,
        ).group
    )
    return Composition(static, drawing.route, drawing.foreground)


def end_card(spec: SceneSpec, t: Theme) -> Composition:
    data = _visual(spec, EndCard)
    static = VGroup()
    lock = logo.lockup("stacked", "full")
    height = 250.0
    width = lock.width * height / lock.height
    shapes, route = _logo_shapes("full", "stacked", (cv.WIDTH - width) / 2, 250, height)
    static.add(shapes)
    heading = t.video_type("heading-2")
    static.add(
        cv.text_line(data.heading, heading, t.color("ink"), cv.WIDTH / 2, 640, align="center")
    )
    if data.next_up:
        body = t.video_type("body").weighted(450)
        static.add(
            cv.text_line(data.next_up, body, t.color("muted"), cv.WIDTH / 2, 706, align="center")
        )
    if data.notice:
        note = t.video_type("caption")
        lines = cv.wrap(data.notice, note, 1280)
        base = 1000 - (len(lines) - 1) * note.line_height
        static.add(cv.line((MARGIN, base - 64), (cv.WIDTH - MARGIN, base - 64), t.color("grid"), 2))
        static.add(
            cv.text_block(
                lines, note, t.color("muted"), cv.WIDTH / 2, base, 1280, align="center"
            ).group
        )
    return Composition(static, route, VGroup())


TEMPLATES = {
    "title_card": title_card,
    "objectives": objectives,
    "key_points": key_points,
    "tactical_map": tactical_map,
    "end_card": end_card,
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
        comp = TEMPLATES[self.spec.template](self.spec, t)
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
