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
from collections.abc import Sequence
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
LETTERS = "ABCDE"


def _rgb(hex_value: str) -> RGBColor:
    h = hex_value.lstrip("#")
    return RGBColor(int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))  # type: ignore[no-untyped-call]


def _no_line(shape: object) -> None:
    shape.line.fill.background()  # type: ignore[attr-defined]


BALANCE_MEASURE = 0.94  # balanced lines leave 6 % slack, so viewers never re-wrap them
WRAP_MEASURE = 0.98  # 2 % allowance: our measurement has no kerning


def slide_lines(text: str, style: TypeStyle, width: float, *, balance: bool = False) -> list[str]:
    """The lines ``text`` occupies in a box ``width`` pt wide (PPTX: Regular or Bold only)."""
    weight = 700 if style.weight >= 600 else 400
    if balance:
        return fonts.wrap_balanced(text, style.size, weight, 100, width * BALANCE_MEASURE)
    return fonts.wrap(text, style.size, weight, 100, width * WRAP_MEASURE)


def _fit(
    text: str, ladder: Sequence[tuple[TypeStyle, int]], width: float
) -> tuple[TypeStyle, list[str]]:
    """The first ``(style, max lines)`` step of ``ladder`` that sets ``text`` balanced."""
    for style, max_lines in ladder:
        lines = slide_lines(text, style, width, balance=True)
        if len(lines) <= max_lines:
            return style, lines
    raise ValueError(f"{text[:40]!r}... does not fit the slide at any step of the type ladder")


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
        round_cap: bool = True,
    ) -> None:
        conn = self.slide.shapes.add_connector(
            MSO_CONNECTOR.STRAIGHT, Pt(x1), Pt(y1), Pt(x2), Pt(y2)
        )
        conn.line.color.rgb = _rgb(hex_value)
        conn.line.width = Pt(pt)
        if dotted:
            conn.line.dash_style = MSO_LINE_DASH_STYLE.ROUND_DOT
        if round_cap:
            conn.line._get_or_add_ln().set("cap", "rnd")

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
    p.text(MARGIN, top, 600, deck.footer, style, colour)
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
    # Titles step down display (3 lines) -> heading 1 (4) -> heading 2 (4), subtitles body (3)
    # -> small (4), and the block is laid out from the real line counts, so nothing can overlap.
    # TITLE_MAX_CHARS and SUBTITLE_MAX_CHARS are enforced by the model and tested at their maximum.
    display, lines = _fit(
        s.title,
        [
            (t.slide_type("display"), 3),
            (t.slide_type("heading-1"), 4),
            (t.slide_type("heading-2"), 4),
        ],
        width,
    )
    eyebrow = t.slide_type("heading-3")
    body, sub_lines = (
        _fit(
            s.subtitle,
            [(t.slide_type("body").weighted(400), 3), (t.slide_type("small").weighted(400), 4)],
            width,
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
    y = 290 - block / 2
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
    eyebrow = t.slide_type("heading-3")
    display = t.slide_type("display")
    p.text(MARGIN, 190, 640, s.eyebrow, eyebrow, t.color("route_tint"))
    p.text(MARGIN, 190 + eyebrow.line_height + 12, 720, s.title, display, t.color("surface"))
    p.picture(assets["mark_white"], SLIDE_W - MARGIN - 44, 48, 44)
    _footer(p, deck, number, inverse=True)


def _heading(p: _Painter, text: str) -> float:
    style = p.t.slide_type("heading-1")
    return 56 + p.text(
        MARGIN, 56, SLIDE_W - 2 * MARGIN, text, style, p.t.color("ink"), balance=True
    )


def _content(p: _Painter, s: ContentSlide, deck: Deck, number: int) -> None:
    t = p.t
    p.background(t.color("board"))
    y = _heading(p, s.heading) + 28
    body = t.slide_type("body").weighted(400)
    width = 600.0
    if s.style == "route":
        # Objectives as stops on one route, ending at the target (as in the video).
        gap = 18.0
        nodes = []
        for bullet in s.bullets:
            nodes.append((MARGIN + 9, y + body.line_height / 2))
            y += p.text(MARGIN + 36, y, width, bullet, body, t.color("ink")) + gap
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
            y += p.text(MARGIN + 28, y, width, bullet, body, t.color("ink")) + 14
    _footer(p, deck, number)


def _diagram(
    p: _Painter, s: DiagramSlide, deck: Deck, number: int, assets: dict[str, Path]
) -> None:
    t = p.t
    p.background(t.color("board"))
    y = _heading(p, s.heading) + 20
    width = 528.0
    p.picture(assets["diagram"], MARGIN, y, width)
    image_bottom = y + width * 9 / 16
    small = t.slide_type("small").weighted(400)
    if s.caption:
        p.text(
            MARGIN,
            image_bottom + 8,
            width,
            s.caption,
            t.slide_type("caption").weighted(400),
            t.color("muted"),
        )
    # Legend: the same symbols as the video key.
    lx = MARGIN + width + 40
    p.text(lx, y, 200, "Key", small.weighted(700), t.color("muted"))
    ly = y + small.line_height + 14
    roles = {m.role for m in s.diagram.markers}
    styles = {pth.style for pth in s.diagram.paths}
    rows: list[tuple[str, str]] = []
    if "ally" in roles:
        rows.append(("side_a", "Side A"))
    if "enemy" in roles:
        rows.append(("side_b", "Side B"))
    if s.diagram.paths:
        rows.append(("primary", "Primary route"))
    if styles & {"rotation", "retreat", "throwable"}:
        rows.append(("alternative", "Alternative route"))
    rows.append(("target", "Target"))
    for kind, label in rows:
        cy = ly + small.line_height / 2
        cx = lx + 10
        if kind == "side_a":
            p.oval(cx, cy, 6.5, t.color("teal"))
        elif kind == "side_b":
            p.rect(cx - 7.5, cy - 6.5, 15, 13, t.color("ember"), shape=MSO_SHAPE.ISOSCELES_TRIANGLE)
        elif kind == "primary":
            p.line(cx - 9, cy, cx + 9, cy, t.color("teal"), 3.5)
        elif kind == "alternative":
            p.line(cx - 9, cy, cx + 9, cy, t.color("teal"), 3.5, dotted=True)
        else:
            p.target(cx, cy, 0.85)
        p.text(lx + 30, ly, 180, label, small, t.color("ink"))
        ly += small.line_height + 10
    note = t.slide_type("caption").weighted(400)
    p.text(
        lx,
        image_bottom - 2 * note.line_height,
        210,
        "Original schematic, not a real map layout.",
        note,
        t.color("muted"),
    )
    _footer(p, deck, number)


def _quiz(p: _Painter, s: QuizSlide, deck: Deck, number: int) -> None:
    t = p.t
    p.background(t.color("board"))
    eyebrow = t.slide_type("heading-3")
    p.text(MARGIN, 52, 600, s.eyebrow, eyebrow, t.color("route"))
    stem = t.slide_type("heading-2")
    y = 52 + eyebrow.line_height + 8
    y += p.text(MARGIN, y, 760, s.question.stem, stem, t.color("ink"), balance=True) + 28
    body = t.slide_type("body").weighted(400)
    row_h = 48.0
    for index, option in enumerate(s.question.options):
        p.rect(
            MARGIN,
            y,
            720,
            row_h,
            t.color("surface"),
            line=t.color("grid"),
            line_pt=1,
            radius=t.radius["md"],
        )
        p.rect(MARGIN + 10, y + 10, 28, 28, t.color("route_tint"), radius=t.radius["sm"])
        label_style = body.weighted(700)
        p.text(
            MARGIN + 10,
            y + 10,
            28,
            LETTERS[index],
            label_style,
            t.color("route"),
            align=PP_ALIGN.CENTER,
            h=28,
            anchor=MSO_ANCHOR.MIDDLE,
        )
        p.text(MARGIN + 56, y, 650, option, body, t.color("ink"), h=row_h, anchor=MSO_ANCHOR.MIDDLE)
        y += row_h + 10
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
    num = t.slide_type("heading-2")
    body = t.slide_type("body").weighted(400)
    for index, point in enumerate(s.points, start=1):
        if index > 1:
            p.line(MARGIN, y - 10, SLIDE_W - MARGIN, y - 10, t.color("grid"), 1, round_cap=False)
        p.text(
            MARGIN,
            y - (num.line_height - body.line_height) / 2,
            40,
            str(index),
            num,
            t.color("route"),
        )
        y += p.text(MARGIN + 52, y, 700, point, body, t.color("ink")) + 20
    caption = t.slide_type("caption").weighted(400)
    if s.notice:
        lines = len(slide_lines(s.notice, caption, 600))
        p.text(
            MARGIN + 160,
            FOOTER_BASELINE - lines * caption.line_height + 4,
            600,
            s.notice,
            caption,
            t.color("muted"),
        )
    p.picture(assets["lockup"], MARGIN, FOOTER_BASELINE - 22, 104)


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
    path.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(path))
    return path
