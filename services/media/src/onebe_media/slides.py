"""16:9 brand slide decks with python-pptx.

Slides are drawn on the blank layout with explicit shapes and text boxes, so no default
template look (placeholder boxes, Calibri, theme bullets) leaks in. The deck's theme fonts
are set to Archivo too, so text a user adds later also defaults to the brand font.

PPTX cannot embed Archivo: a viewer needs Archivo installed (free, OFL) or PowerPoint will
substitute a fallback. Archivo's width axis and in-between weights (650) are not expressible
in PPTX, so slides use the named Regular and Bold instances.
"""

from __future__ import annotations

import io
import zipfile
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from lxml import etree
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.dml import MSO_LINE_DASH_STYLE
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from pptx.oxml.ns import qn
from pptx.presentation import Presentation as PresentationType
from pptx.slide import Slide as PptxSlide
from pptx.util import Emu, Pt

from onebe_media import fonts
from onebe_media.legend import LEGEND_TEXT, legend_kinds
from onebe_media.models import (
    ContentSlide,
    Deck,
    DiagramSlide,
    QuizSlide,
    SectionSlide,
    SummarySlide,
    TitleSlide,
)
from onebe_media.theme import Theme, TypeStyle, mix, theme

SLIDE_W, SLIDE_H = 960.0, 540.0  # points (13.333 x 7.5 in)
MARGIN = 64.0
FOOTER_BASELINE = 512.0
CONTENT_W = SLIDE_W - 2 * MARGIN
LOCKUP_ASPECT = 96 / 480  # the horizontal lockup PNG's height / width
CONTENT_BOTTOM = FOOTER_BASELINE - 20.0 - 16.0  # above the footer's line box, with a gap
LETTERS = "ABCDE"


def _rgb(hex_value: str) -> RGBColor:
    h = hex_value.lstrip("#")
    return RGBColor(int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))  # type: ignore[no-untyped-call]


def _no_line(shape: object) -> None:
    shape.line.fill.background()  # type: ignore[attr-defined]


class SlideLayoutError(ValueError):
    """Slide text does not fit its box at any step of the type ladder."""


BALANCE_MEASURE = 0.94  # balanced lines leave 6 % slack, so viewers never re-wrap them
WRAP_MEASURE = 0.98  # 2 % allowance: our measurement has no kerning


def slide_lines(text: str, style: TypeStyle, width: float, *, balance: bool = False) -> list[str]:
    """The lines ``text`` occupies in a box ``width`` pt wide (PPTX: Regular or Bold only).

    Raises :class:`SlideLayoutError` if a single word is wider than the box.
    """
    weight = 700 if style.weight >= 600 else 400
    if balance:
        lines = fonts.wrap_balanced(text, style.size, weight, 100, width * BALANCE_MEASURE)
    else:
        lines = fonts.wrap(text, style.size, weight, 100, width * WRAP_MEASURE)
    if not fonts.fits_width(lines, style.size, weight, 100, width):
        raise SlideLayoutError(f"{text[:40]!r}... has a word wider than its {width:.0f} pt box")
    return lines


def _fit(
    text: str, ladder: Sequence[tuple[TypeStyle, int]], width: float, what: str = "text"
) -> tuple[TypeStyle, list[str]]:
    """The first ``(style, max lines)`` step of ``ladder`` that sets ``text`` balanced."""
    for style, max_lines in ladder:
        try:
            lines = slide_lines(text, style, width, balance=True)
        except SlideLayoutError:
            continue
        if len(lines) <= max_lines:
            return style, lines
    raise SlideLayoutError(f"{what} {text[:40]!r}... does not fit the slide at any type size")


class _Painter:
    """Draws on one slide in points, top-left origin."""

    def __init__(self, slide: PptxSlide, t: Theme) -> None:
        self.slide = slide
        self.t = t

    def background(self, hex_value: str) -> None:
        fill = self.slide.background.fill
        fill.solid()
        fill.fore_color.rgb = _rgb(hex_value)

    def rect(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        fill: str | None,
        *,
        line: str | None = None,
        line_pt: float = 0,
        radius: float = 0,
        shape: MSO_SHAPE | None = None,
    ) -> object:
        kind = shape or (MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE)
        mob = self.slide.shapes.add_shape(kind, Pt(x), Pt(y), Pt(w), Pt(h))
        mob.shadow.inherit = False
        if kind == MSO_SHAPE.ROUNDED_RECTANGLE and radius:
            mob.adjustments[0] = min(0.5, radius / min(w, h))
        if fill:
            mob.fill.solid()
            mob.fill.fore_color.rgb = _rgb(fill)
        else:
            mob.fill.background()
        if line:
            mob.line.color.rgb = _rgb(line)
            mob.line.width = Pt(line_pt)
        else:
            _no_line(mob)
        if mob.has_text_frame:
            mob.text_frame.text = ""
        return mob

    def oval(
        self,
        cx: float,
        cy: float,
        r: float,
        fill: str | None,
        *,
        line: str | None = None,
        line_pt: float = 0,
    ) -> object:
        return self.rect(
            cx - r, cy - r, 2 * r, 2 * r, fill, line=line, line_pt=line_pt, shape=MSO_SHAPE.OVAL
        )

    def target(self, cx: float, cy: float, scale: float = 1.0) -> None:
        """The amber target ring with an ink centre."""
        t = self.t
        self.oval(
            cx, cy, 8.5 * scale, t.color("surface"), line=t.color("marker"), line_pt=3.5 * scale
        )
        self.oval(cx, cy, 2.8 * scale, t.color("ink"))

    def line(
        self,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        hex_value: str,
        pt: float,
        *,
        dotted: bool = False,
        dashed: bool = False,
        round_cap: bool = True,
        arrow: bool = False,
    ) -> None:
        conn = self.slide.shapes.add_connector(
            MSO_CONNECTOR.STRAIGHT, Pt(x1), Pt(y1), Pt(x2), Pt(y2)
        )
        conn.line.color.rgb = _rgb(hex_value)
        conn.line.width = Pt(pt)
        if dotted:
            conn.line.dash_style = MSO_LINE_DASH_STYLE.ROUND_DOT
        elif dashed:
            conn.line.dash_style = MSO_LINE_DASH_STYLE.DASH
        if round_cap:
            conn.line._get_or_add_ln().set("cap", "rnd")
        if arrow:  # a triangle arrowhead at the end point
            end = etree.SubElement(conn.line._get_or_add_ln(), qn("a:tailEnd"))
            end.set("type", "triangle")
            end.set("w", "med")
            end.set("len", "med")

    def text(
        self,
        x: float,
        y: float,
        w: float,
        text: str | Sequence[str],
        style: TypeStyle,
        hex_value: str,
        *,
        align: PP_ALIGN = PP_ALIGN.LEFT,
        h: float | None = None,
        anchor: MSO_ANCHOR = MSO_ANCHOR.TOP,
        balance: bool = False,
    ) -> float:
        """A text box whose first line box starts at ``y``. Returns the box height.

        ``balance`` sets explicit line breaks at balanced points (see :func:`slide_lines`), for
        headings. Breaks are written as real ``<a:br/>`` elements, never as control
        characters in run text.
        """
        paragraphs = [text] if isinstance(text, str) else list(text)
        laid = [slide_lines(para, style, w, balance=balance) for para in paragraphs]
        height = h if h is not None else sum(len(lines) for lines in laid) * style.line_height
        box = self.slide.shapes.add_textbox(Pt(x), Pt(y), Pt(w), Pt(height))
        frame = box.text_frame
        frame.word_wrap = True
        frame.auto_size = MSO_AUTO_SIZE.NONE
        frame.vertical_anchor = anchor
        frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = Emu(0)
        for index, lines in enumerate(laid):
            para = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
            para.alignment = align
            para.line_spacing = Pt(style.line_height)
            para.space_before = para.space_after = Pt(0)
            # Balanced text gets one run per line with <a:br/> between; otherwise one run
            # and the viewer wraps it inside the box.
            for line_index, line in enumerate(lines if balance else [paragraphs[index]]):
                if line_index:
                    para.add_line_break()
                run = para.add_run()
                run.text = line
                font = run.font
                font.name = fonts.FAMILY
                font.size = Pt(style.size)
                font.bold = style.weight >= 600
                font.color.rgb = _rgb(hex_value)
        return height

    def picture(self, image: Path | io.BytesIO, x: float, y: float, w: float) -> None:
        source = str(image) if isinstance(image, Path) else image
        self.slide.shapes.add_picture(source, Pt(x), Pt(y), width=Pt(w))


def _set_theme_fonts(prs: PresentationType) -> None:
    part = prs.slide_master.part.part_related_by(RT.THEME)
    root = etree.fromstring(part.blob)
    for tag in ("a:majorFont", "a:minorFont"):
        for latin in root.iter(qn(tag)):
            latin.find(qn("a:latin")).set("typeface", fonts.FAMILY)
    part._blob = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)


def _footer(p: _Painter, deck: Deck, number: int, *, inverse: bool = False) -> None:
    t = p.t
    style = t.slide_type("caption").weighted(400)
    colour = t.color("route_tint") if inverse else t.color("muted")
    top = FOOTER_BASELINE - style.line_height
    _fit(deck.footer, [(style, 1)], 720, "footer")
    p.text(MARGIN, top, 720, deck.footer, style, colour)
    p.text(SLIDE_W - MARGIN - 80, top, 80, str(number), style, colour, align=PP_ALIGN.RIGHT)


def _grid(p: _Painter, x0: float, x1: float, step: float, on: str) -> None:
    colour = mix(p.t.color("surface"), on, 0.12)
    x = x0 + step
    while x < x1 - 1:
        p.line(x, 0, x, SLIDE_H, colour, 1, round_cap=False)
        x += step
    y = step - 18
    while y < SLIDE_H:
        p.line(x0, y, x1, y, colour, 1, round_cap=False)
        y += step


def _title(p: _Painter, s: TitleSlide, deck: Deck, assets: dict[str, Path]) -> None:
    t = p.t
    p.background(t.color("board"))
    panel = 624.0
    p.rect(panel, 0, SLIDE_W - panel, SLIDE_H, t.color("route"))
    _grid(p, panel, SLIDE_W, 48, t.color("route"))
    p.picture(assets["mark_white"], panel + 72, 156, 196)
    p.picture(assets["lockup"], MARGIN, 48, 112)
    width = panel - MARGIN - 56
    # Titles step down display (3 lines) -> heading 1, 2, 3 (4 each), subtitles body (3)
    # -> small (4) -> caption (5), and the block is laid out from the real line counts, so
    # nothing can overlap.
    # TITLE_MAX_CHARS and SUBTITLE_MAX_CHARS are enforced by the model and tested at their maximum.
    display, lines = _fit(
        s.title,
        [
            (t.slide_type("display"), 3),
            (t.slide_type("heading-1"), 4),
            (t.slide_type("heading-2"), 4),
            (t.slide_type("heading-3"), 4),
        ],
        width,
        "title",
    )
    eyebrow = t.slide_type("heading-3")
    body, sub_lines = (
        _fit(
            s.subtitle,
            [
                (t.slide_type("body").weighted(400), 3),
                (t.slide_type("small").weighted(400), 4),
                (t.slide_type("caption").weighted(400), 5),
            ],
            width,
            "subtitle",
        )
        if s.subtitle
        else (t.slide_type("body"), [])
    )
    eyebrow_h = (
        len(slide_lines(s.eyebrow, eyebrow, width)) * eyebrow.line_height if s.eyebrow else 0
    )
    block = (
        (eyebrow_h + 12 if s.eyebrow else 0)
        + len(lines) * display.line_height
        + (16 + len(sub_lines) * body.line_height if sub_lines else 0)
    )
    region_top, region_bottom = 48 + 112 * LOCKUP_ASPECT + 24, SLIDE_H - 48
    if block > region_bottom - region_top:
        raise SlideLayoutError("title slide: eyebrow, title and subtitle do not fit; shorten them")
    y = min(max(290 - block / 2, region_top), region_bottom - block)
    if s.eyebrow:
        y += p.text(MARGIN, y, width, s.eyebrow, eyebrow, t.color("route")) + 12
    y += p.text(MARGIN, y, width, s.title, display, t.color("ink"), balance=True) + 16
    if s.subtitle:
        p.text(MARGIN, y, width, s.subtitle, body, t.color("muted"), balance=True)


def _section(
    p: _Painter, s: SectionSlide, deck: Deck, number: int, assets: dict[str, Path]
) -> None:
    t = p.t
    p.background(t.color("route"))
    _grid(p, 0, SLIDE_W, 48, t.color("route"))
    eyebrow, eyebrow_lines = _fit(
        s.eyebrow, [(t.slide_type("heading-3"), 1), (t.slide_type("heading-3"), 2)], 640, "eyebrow"
    )
    display, _ = _fit(
        s.title,
        [
            (t.slide_type("display"), 2),
            (t.slide_type("heading-1"), 2),
            (t.slide_type("heading-2"), 3),
        ],
        720,
        "section title",
    )
    p.text(MARGIN, 190, 640, s.eyebrow, eyebrow, t.color("route_tint"), balance=True)
    p.text(
        MARGIN,
        190 + len(eyebrow_lines) * eyebrow.line_height + 12,
        720,
        s.title,
        display,
        t.color("surface"),
        balance=True,
    )
    p.picture(assets["mark_white"], SLIDE_W - MARGIN - 44, 48, 44)
    _footer(p, deck, number, inverse=True)


HEADING_TOP = 56.0


HEADING_STEPS = ("heading-1", "heading-2", "heading-3")


def _heading_style(t: Theme, text: str, first: int = 0) -> tuple[TypeStyle, list[str]]:
    """The heading's style and lines, from ``HEADING_STEPS[first]`` down, within two lines."""
    ladder = [(t.slide_type(name), 2) for name in HEADING_STEPS[first:]]
    return _fit(text, ladder, CONTENT_W, "heading")


def _heading_height(t: Theme, text: str, first: int = 0) -> float:
    style, lines = _heading_style(t, text, first)
    return len(lines) * style.line_height


def _heading(p: _Painter, text: str, first: int = 0) -> float:
    """The slide heading, stepped down to stay within two lines. Returns its bottom."""
    style, _ = _heading_style(p.t, text, first)
    return HEADING_TOP + p.text(
        MARGIN, HEADING_TOP, CONTENT_W, text, style, p.t.color("ink"), balance=True
    )


def _fit_rows(
    texts: Sequence[str],
    ladder: Sequence[tuple[TypeStyle, float, float]],
    available: float,
    row: Callable[[TypeStyle, int], float] | None = None,
    what: str = "list",
) -> tuple[TypeStyle, float, float]:
    """The first ``(style, gap, width)`` step whose rows fit ``available`` pt (or raise)."""
    for style, gap, width in ladder:
        try:
            counts = [len(slide_lines(text, style, width)) for text in texts]
        except SlideLayoutError:
            continue
        heights = [row(style, n) if row else n * style.line_height for n in counts]
        if sum(heights) + gap * (len(texts) - 1) <= available:
            return style, gap, width
    raise SlideLayoutError(
        f"{what}: {len(texts)} items do not fit on the slide at any type size; shorten or split"
    )


def _content(p: _Painter, s: ContentSlide, deck: Deck, number: int) -> None:
    t = p.t
    p.background(t.color("board"))
    y = _heading(p, s.heading) + 28
    indent = 36.0 if s.style == "route" else 28.0
    full = CONTENT_W - indent
    body, gap, width = _fit_rows(
        s.bullets,
        [
            (t.slide_type("body").weighted(400), 18.0 if s.style == "route" else 14.0, 640.0),
            (t.slide_type("small").weighted(400), 12.0, full),
            (t.slide_type("caption").weighted(400), 10.0, full),
        ],
        CONTENT_BOTTOM - y,
        what="bullets",
    )
    if s.style == "route":
        # Objectives as stops on one route, ending at the target (as in the video).
        nodes = []
        for bullet in s.bullets:
            nodes.append((MARGIN + 9, y + body.line_height / 2))
            y += p.text(MARGIN + indent, y, width, bullet, body, t.color("ink")) + gap
        p.line(*nodes[0], *nodes[-1], t.color("route"), 2.5)
        for index, (cx, cy) in enumerate(nodes):
            if index == len(nodes) - 1:
                p.target(cx, cy, 0.9)
            elif index == 0:
                p.oval(cx, cy, 5.5, t.color("route"))
            else:
                p.oval(cx, cy, 4.5, t.color("board"), line=t.color("route"), line_pt=2)
    else:
        for bullet in s.bullets:
            p.oval(MARGIN + 5, y + body.line_height / 2, 4.5, t.color("route"))
            y += p.text(MARGIN + indent, y, width, bullet, body, t.color("ink")) + gap
    _footer(p, deck, number)


@dataclass(frozen=True)
class KeyStyle:
    text: TypeStyle
    note: TypeStyle  # the "original schematic" note under the key
    gap: float  # between rows
    header_gap: float
    scale: float  # symbol size


SCHEMATIC_NOTE = "Original schematic, not a real map layout."
NOTE_W = 210.0


def _key_styles(t: Theme) -> list[KeyStyle]:
    caption = t.slide_type("caption").weighted(400)
    return [
        KeyStyle(t.slide_type("small").weighted(400), caption, 10.0, 14.0, 1.0),
        KeyStyle(t.slide_type("caption").weighted(400), caption, 5.0, 8.0, 0.8),
    ]


def _key_height(kinds: Sequence[str], k: KeyStyle, column_w: float) -> float:
    note = len(slide_lines(SCHEMATIC_NOTE, k.note, NOTE_W)) * k.note.line_height
    rows = len(kinds) * (k.text.line_height + k.gap)
    return k.text.line_height + k.header_gap + rows + 6 + note


def _diagram_key(
    p: _Painter, kinds: Sequence[str], k: KeyStyle, lx: float, y: float, image_bottom: float
) -> None:
    t = p.t
    column_w = SLIDE_W - MARGIN - lx
    p.text(lx, y, column_w, "Key", k.text.weighted(700), t.color("muted"))
    ly = y + k.text.line_height + k.header_gap
    q = k.scale
    for kind in kinds:
        cy = ly + k.text.line_height / 2
        cx = lx + 10
        if kind == "side_a":
            p.oval(cx, cy, 6.5 * q, t.color("teal"))
        elif kind == "side_b":
            p.rect(
                cx - 7.5 * q,
                cy - 6.5 * q,
                15 * q,
                13 * q,
                t.color("ember"),
                shape=MSO_SHAPE.ISOSCELES_TRIANGLE,
            )
        elif kind == "primary":
            p.line(cx - 9, cy, cx + 9, cy, t.color("teal"), 3.5 * q)
        elif kind == "alternative":
            p.line(cx - 9, cy, cx + 9, cy, t.color("teal"), 3.5 * q, dotted=True)
        elif kind == "retreat":  # long dashes ending in an arrowhead
            p.line(
                cx - 10,
                cy,
                cx + 10,
                cy,
                t.color("muted"),
                2.5 * q,
                dashed=True,
                arrow=True,
                round_cap=False,
            )
        elif kind == "throwable":  # dots ending in a landing ring
            p.line(cx - 10, cy, cx + 4, cy, t.color("ink"), 3 * q, dotted=True)
            p.oval(cx + 8, cy, 3.2 * q, t.color("board"), line=t.color("ink"), line_pt=1.5 * q)
        elif kind == "sight":
            p.line(cx - 9, cy, cx + 9, cy, t.color("muted"), 1.5 * q, dashed=True)
        else:
            p.target(cx, cy, 0.85 * q)
        p.text(lx + 30, ly, column_w - 30, LEGEND_TEXT[kind], k.text, t.color("ink"))
        ly += k.text.line_height + k.gap
    note_h = len(slide_lines(SCHEMATIC_NOTE, k.note, NOTE_W)) * k.note.line_height
    p.text(
        lx,
        max(ly + 6, image_bottom - note_h),
        NOTE_W,
        SCHEMATIC_NOTE,
        k.note,
        t.color("muted"),
    )


def _diagram_fit(
    t: Theme,
    text: str | None,
    kinds: Sequence[str],
    y: float,
    caption: TypeStyle,
    first: int,
) -> tuple[int, float, KeyStyle] | None:
    """The first image width and key style that fit below ``y`` (or None)."""
    for width in DIAGRAM_WIDTHS:
        caption_h = 8 + len(slide_lines(text, caption, width)) * caption.line_height if text else 0
        if y + width * 9 / 16 + caption_h > CONTENT_BOTTOM:
            continue
        column_w = SLIDE_W - MARGIN - (MARGIN + width + 40)
        for key_style in _key_styles(t):
            if y + _key_height(kinds, key_style, column_w) <= CONTENT_BOTTOM:
                return first, width, key_style
    return None


DIAGRAM_WIDTHS = (528.0, 480.0, 432.0, 384.0)


def _diagram(
    p: _Painter, s: DiagramSlide, deck: Deck, number: int, assets: dict[str, Path]
) -> None:
    t = p.t
    p.background(t.color("board"))
    caption = t.slide_type("caption").weighted(400)
    kinds = legend_kinds(s.diagram)
    # The largest image (16:9) that leaves room for its caption above the footer, with a key
    # that fits beside it. The key steps down to caption size for boards with many entries;
    # if even the smallest image does not fit, the heading steps down a size.
    chosen: tuple[int, float, KeyStyle] | None = None
    for first in range(len(HEADING_STEPS)):
        try:
            y = HEADING_TOP + _heading_height(t, s.heading, first) + 20
        except SlideLayoutError:
            break
        chosen = _diagram_fit(t, s.caption, kinds, y, caption, first)
        if chosen:
            break
    if chosen is None:
        raise SlideLayoutError(
            "diagram slide: heading, image, caption and key do not fit; shorten the heading or "
            "caption"
        )
    first, width, key = chosen
    y = _heading(p, s.heading, first) + 20
    p.picture(assets["diagram"], MARGIN, y, width)
    image_bottom = y + width * 9 / 16
    if s.caption:
        p.text(MARGIN, image_bottom + 8, width, s.caption, caption, t.color("muted"))
    # Key: the same entries and symbols as the video key (onebe_media.legend).
    _diagram_key(p, legend_kinds(s.diagram), key, MARGIN + width + 40, y, image_bottom)
    _footer(p, deck, number)


OPTION_ROW_MIN = 48.0
OPTION_GAP = 10.0


def _quiz(p: _Painter, s: QuizSlide, deck: Deck, number: int) -> None:
    t = p.t
    p.background(t.color("board"))
    eyebrow, eyebrow_lines = _fit(
        s.eyebrow, [(t.slide_type("heading-3"), 1), (t.slide_type("heading-3"), 2)], 600, "eyebrow"
    )
    p.text(MARGIN, 52, 600, s.eyebrow, eyebrow, t.color("route"), balance=True)
    top = 52 + len(eyebrow_lines) * eyebrow.line_height + 8
    option_w = CONTENT_W - 56 - 16

    def row(style: TypeStyle, n: int) -> float:
        return max(OPTION_ROW_MIN if n == 1 else 0.0, n * style.line_height + 18)

    # The stem and the options step down together until both fit above the footer.
    chosen: tuple[TypeStyle, TypeStyle] | None = None
    for stem_style, max_lines in (
        (t.slide_type("heading-2"), 3),
        (t.slide_type("heading-3"), 4),
        (t.slide_type("body").weighted(700), 5),
    ):
        lines = slide_lines(s.question.stem, stem_style, CONTENT_W, balance=True)
        if len(lines) > max_lines:
            continue
        y = top + len(lines) * stem_style.line_height + 28
        try:
            body, _, _ = _fit_rows(
                s.question.options,
                [
                    (t.slide_type("body").weighted(400), OPTION_GAP, option_w),
                    (t.slide_type("small").weighted(400), OPTION_GAP, option_w),
                    (t.slide_type("caption").weighted(400), OPTION_GAP / 2, option_w),
                ],
                CONTENT_BOTTOM - y,
                row,
                "options",
            )
        except SlideLayoutError:
            continue
        chosen = (stem_style, body)
        break
    if chosen is None:
        raise SlideLayoutError("quiz slide: the question and its options do not fit; shorten them")
    stem_style, body = chosen
    gap = OPTION_GAP / 2 if body.size < t.slide_type("small").size else OPTION_GAP
    y = top + p.text(
        MARGIN, top, CONTENT_W, s.question.stem, stem_style, t.color("ink"), balance=True
    )
    y += 28
    for index, option in enumerate(s.question.options):
        row_h = row(body, len(slide_lines(option, body, option_w)))
        p.rect(
            MARGIN,
            y,
            CONTENT_W,
            row_h,
            t.color("surface"),
            line=t.color("grid"),
            line_pt=1,
            radius=t.radius["md"],
        )
        p.rect(MARGIN + 10, y + 10, 28, 28, t.color("route_tint"), radius=t.radius["sm"])
        p.text(
            MARGIN + 10,
            y + 10,
            28,
            LETTERS[index],
            t.slide_type("body").weighted(700),
            t.color("route"),
            align=PP_ALIGN.CENTER,
            h=28,
            anchor=MSO_ANCHOR.MIDDLE,
        )
        p.text(
            MARGIN + 56,
            y,
            option_w,
            option,
            body,
            t.color("ink"),
            h=row_h,
            anchor=MSO_ANCHOR.MIDDLE,
        )
        y += row_h + gap
    notes = p.slide.notes_slide.notes_text_frame
    if notes is None:
        raise RuntimeError("The notes slide has no text frame")
    answer = (
        f"Answer: {LETTERS[s.question.answer_index]}. {s.question.options[s.question.answer_index]}"
    )
    notes.text = answer + (f"\n{s.question.explanation}" if s.question.explanation else "")
    for para in notes.paragraphs:
        for run in para.runs:
            run.font.name = fonts.FAMILY
    _footer(p, deck, number)


def _summary(
    p: _Painter, s: SummarySlide, deck: Deck, number: int, assets: dict[str, Path]
) -> None:
    t = p.t
    p.background(t.color("board"))
    y = _heading(p, s.heading) + 24
    caption = t.slide_type("caption").weighted(400)
    notice_w = CONTENT_W - 160
    notice_lines = len(slide_lines(s.notice, caption, notice_w))
    notice_top = FOOTER_BASELINE - notice_lines * caption.line_height + 4
    large, small = t.slide_type("body").weighted(400), t.slide_type("small").weighted(400)
    smallest = t.slide_type("caption").weighted(400)

    def numeral(style: TypeStyle) -> TypeStyle:
        if style.size >= large.size:
            return t.slide_type("heading-2")
        return t.slide_type("heading-3" if style.size >= small.size else "body").weighted(700)

    def row(style: TypeStyle, n: int) -> float:
        return max(n * style.line_height, numeral(style).line_height)

    body, gap, width = _fit_rows(
        s.points,
        [(large, 20.0, 700.0), (small, 14.0, CONTENT_W - 52), (smallest, 10.0, CONTENT_W - 52)],
        min(notice_top, FOOTER_BASELINE - 22) - 16 - y,
        row,
        "summary points",
    )
    num = numeral(body)
    for index, point in enumerate(s.points, start=1):
        if index > 1:
            p.line(
                MARGIN,
                y - gap / 2,
                SLIDE_W - MARGIN,
                y - gap / 2,
                t.color("grid"),
                1,
                round_cap=False,
            )
        h = row(body, len(slide_lines(point, body, width)))
        p.text(
            MARGIN,
            y + (body.line_height - num.line_height) / 2,
            40,
            str(index),
            num,
            t.color("route"),
        )
        p.text(MARGIN + 52, y, width, point, body, t.color("ink"))
        y += h + gap
    p.text(MARGIN + 160, notice_top, notice_w, s.notice, caption, t.color("muted"))
    p.picture(assets["lockup"], MARGIN, FOOTER_BASELINE - 22, 104)


def check_slide(slide: PptxSlide, number: int) -> None:
    """Raise :class:`SlideLayoutError` if a text box leaves the slide or overlaps another."""
    boxes: list[tuple[str, float, float, float, float]] = []
    for shape in slide.shapes:
        text = shape.text_frame.text if shape.has_text_frame else ""  # type: ignore[attr-defined]
        if not text.strip():
            continue
        box = (
            text[:30],
            shape.left / 12700,
            shape.top / 12700,
            (shape.left + shape.width) / 12700,
            (shape.top + shape.height) / 12700,
        )
        if box[1] < 0 or box[2] < 0 or box[3] > SLIDE_W + 0.5 or box[4] > SLIDE_H + 0.5:
            raise SlideLayoutError(f"slide {number}: {box[0]!r} leaves the slide")
        for other in boxes:
            if box[1] < other[3] and other[1] < box[3] and box[2] < other[4] and other[2] < box[4]:
                raise SlideLayoutError(f"slide {number}: {box[0]!r} overlaps {other[0]!r}")
        boxes.append(box)


def build_deck(deck: Deck, path: Path, assets: dict[str, Path]) -> Path:
    """Write ``deck`` to ``path``. ``assets``: ``lockup``, ``mark_white`` and ``diagram`` PNGs
    (``onebe_media.samples`` renders them with the video renderer, so all media match)."""
    t = theme()
    prs = Presentation()
    prs.slide_width = Pt(SLIDE_W)
    prs.slide_height = Pt(SLIDE_H)
    _set_theme_fonts(prs)
    prs.core_properties.title = deck.title
    prs.core_properties.author = "ONEBE"
    blank = prs.slide_layouts[6]
    for number, spec in enumerate(deck.slides, start=1):
        painter = _Painter(prs.slides.add_slide(blank), t)
        if isinstance(spec, TitleSlide):
            _title(painter, spec, deck, assets)
        elif isinstance(spec, SectionSlide):
            _section(painter, spec, deck, number, assets)
        elif isinstance(spec, ContentSlide):
            _content(painter, spec, deck, number)
        elif isinstance(spec, DiagramSlide):
            _diagram(painter, spec, deck, number, assets)
        elif isinstance(spec, QuizSlide):
            _quiz(painter, spec, deck, number)
        elif isinstance(spec, SummarySlide):
            _summary(painter, spec, deck, number, assets)
        check_slide(painter.slide, number)
    path.parent.mkdir(parents=True, exist_ok=True)
    buffer = io.BytesIO()
    prs.save(buffer)
    path.write_bytes(_reproducible_zip(buffer.getvalue()))
    return path


def _reproducible_zip(data: bytes) -> bytes:
    """The same package with fixed zip timestamps, so equal decks are byte-identical."""
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(data)) as src, zipfile.ZipFile(out, "w") as dst:
        for info in src.infolist():
            fixed = zipfile.ZipInfo(info.filename, date_time=(1980, 1, 1, 0, 0, 0))
            fixed.compress_type = zipfile.ZIP_DEFLATED
            fixed.external_attr = info.external_attr
            dst.writestr(fixed, src.read(info.filename))
    return out.getvalue()
