"""A4 lesson handout with ReportLab (toolkit only), Archivo embedded.

Layout: a header with the vector lockup, the lesson heading, learning objectives drawn as
stops on a route (as in the video), body sections, the lesson diagram (rendered by the video
renderer from the same data), a key-takeaways box and, on every page, the trademark notice
(GAME_IP_POLICY guardrail 2) with "Page n of N". Archivo is subset-embedded as static
instances (see :mod:`onebe_media.fonts`), so the PDF looks the same on every machine.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Any

from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import (
    BaseDocTemplate,
    Flowable,
    Frame,
    Image,
    KeepTogether,
    PageTemplate,
    Paragraph,
    Spacer,
)

from onebe_media import fonts, logo
from onebe_media.legend import LEGEND_TEXT, legend_kinds
from onebe_media.models import LessonDocument
from onebe_media.theme import Theme, TypeStyle, theme

PAGE_W, PAGE_H = A4
MARGIN_X = 56.0
TOP = 96.0  # frame top, below the header
BOTTOM = 84.0  # frame bottom, above the footer
MEASURE_INDENT = 40.0  # body text stays within ~75 characters per line


def _ps(name: str, style: TypeStyle, colour: str, **extra: Any) -> ParagraphStyle:
    return ParagraphStyle(
        name,
        fontName=fonts.reportlab_font(style.weight, style.width),
        fontSize=style.size,
        leading=style.line_height,
        textColor=colour,
        alignment=TA_LEFT,
        **extra,
    )


def _esc(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _colour(value: str | None) -> str:
    if not value:
        raise ValueError("Logo shape without a colour in the generated SVG")
    return value


def draw_lockup(
    c: Canvas,
    x: float,
    top: float,
    height: float,
    layout: str = "horizontal",
    variant: str = "full",
) -> float:
    """Draw the vector lockup with its top-left at (x, top) in page space. Returns width."""
    lock = logo.lockup(layout, variant)  # type: ignore[arg-type]
    k = height / lock.height

    def p(pt: tuple[float, float]) -> tuple[float, float]:
        return x + pt[0] * k, top - pt[1] * k

    for shape in lock.shapes:
        if shape.kind == "circle":
            cx, cy = p(shape.center)
            if shape.stroke:
                c.setStrokeColor(shape.stroke)
                c.setLineWidth(shape.stroke_width * k)
                c.circle(cx, cy, shape.radius * k, stroke=1, fill=0)
            else:
                c.setFillColor(_colour(shape.fill))
                c.circle(cx, cy, shape.radius * k, stroke=0, fill=1)
            continue
        path = c.beginPath()
        for seg in shape.segments:
            if seg[0] == "M":
                path.moveTo(*p(seg[1]))
            elif seg[0] == "L":
                path.lineTo(*p(seg[1]))
            elif seg[0] == "C":
                path.curveTo(*p(seg[1]), *p(seg[2]), *p(seg[3]))
            else:
                path.close()
        if shape.role == "route":
            c.setStrokeColor(_colour(shape.stroke))
            c.setLineWidth(shape.stroke_width * k)
            c.setLineCap(1)
            c.setLineJoin(1)
            c.drawPath(path, stroke=1, fill=0)
        else:
            c.setFillColor(_colour(shape.fill))
            c.drawPath(path, stroke=0, fill=1, fillMode=0)  # even-odd, like the SVG
    return lock.width * k


class _RouteList(Flowable):  # type: ignore[misc]
    """Items as stops on one route: origin node, rings, and the target at the end."""

    def __init__(
        self,
        heading: str,
        items: Sequence[str],
        t: Theme,
        *,
        numbered: bool = False,
        fill: str,
        rule: str | None = None,
    ) -> None:
        super().__init__()
        self.t = t
        self.heading = Paragraph(
            _esc(heading), _ps("rl-h", t.print_type("heading-3"), t.color("ink"))
        )
        self.items = [
            Paragraph(_esc(i), _ps("rl-i", t.print_type("body").weighted(400), t.color("ink")))
            for i in items
        ]
        self.numbered = numbered
        self.fill = fill
        self.rule = rule
        self.pad = 18.0
        self.gap = 10.0
        self.indent = 30.0

    def wrap(self, avail_w: float, avail_h: float) -> tuple[float, float]:
        self.width = avail_w
        inner = avail_w - 2 * self.pad - self.indent
        _, self.heading_h = self.heading.wrap(avail_w - 2 * self.pad, avail_h)
        self.item_h = [p.wrap(inner, avail_h)[1] for p in self.items]
        self.height = (
            2 * self.pad + self.heading_h + 10 + sum(self.item_h) + self.gap * (len(self.items) - 1)
        )
        return self.width, self.height

    def draw(self) -> None:
        c, t = self.canv, self.t
        c.setFillColor(self.fill)
        c.roundRect(0, 0, self.width, self.height, t.radius["md"], stroke=0, fill=1)
        if self.rule:
            c.setFillColor(self.rule)
            c.rect(0, 0, 4, self.height, stroke=0, fill=1)
        y = self.height - self.pad - self.heading_h
        self.heading.drawOn(c, self.pad, y)
        y -= 10
        body = t.print_type("body")
        _, _, cap = fonts.vertical_metrics()
        nodes = []
        for index, (para, h) in enumerate(zip(self.items, self.item_h, strict=True)):
            y -= h
            para.drawOn(c, self.pad + self.indent, y)
            first_baseline = y + h - para.style.fontSize  # ReportLab's first baseline
            nodes.append((self.pad + 9, first_baseline + cap * body.size / 2))
            if index < len(self.items) - 1:
                y -= self.gap
        if self.numbered:
            num = _ps("rl-n", t.print_type("body").weighted(700), t.color("route"))
            for index, (x, cy) in enumerate(nodes, start=1):
                c.setFillColor(t.color("route"))
                c.setFont(num.fontName, num.fontSize)
                c.drawCentredString(x, cy - cap * body.size / 2, str(index))
            return
        c.setStrokeColor(t.color("route"))
        c.setLineWidth(2.5)
        c.line(nodes[0][0], nodes[0][1], nodes[-1][0], nodes[-1][1])
        for index, (x, cy) in enumerate(nodes):
            if index == len(nodes) - 1:
                c.setStrokeColor(t.color("marker"))
                c.setFillColor(t.color("surface"))
                c.setLineWidth(2.5)
                c.circle(x, cy, 5.5, stroke=1, fill=1)
                c.setFillColor(t.color("ink"))
                c.circle(x, cy, 1.9, stroke=0, fill=1)
            elif index == 0:
                c.setFillColor(t.color("route"))
                c.circle(x, cy, 4.5, stroke=0, fill=1)
            else:
                c.setStrokeColor(t.color("route"))
                c.setFillColor(self.fill)
                c.setLineWidth(2)
                c.circle(x, cy, 3.8, stroke=1, fill=1)


class _Key(Flowable):  # type: ignore[misc]
    """The figure's key in one or two rows: the same entries as the video and slide keys."""

    def __init__(self, kinds: Sequence[str], t: Theme) -> None:
        super().__init__()
        self.t = t
        self.kinds = list(kinds)
        self.style = t.print_type("small").weighted(450)
        self.font = fonts.reportlab_font(self.style.weight, self.style.width)
        self.row_h = self.style.line_height + 4

    def _entries(self, avail_w: float) -> list[list[tuple[str, float]]]:
        rows: list[list[tuple[str, float]]] = [[]]
        x = 0.0
        for kind in self.kinds:
            w = 22 + fonts.text_width(LEGEND_TEXT[kind], self.style.size, 450, 100) + 18
            if rows[-1] and x + w > avail_w:
                rows.append([])
                x = 0.0
            rows[-1].append((kind, x))
            x += w
        return rows

    def wrap(self, avail_w: float, avail_h: float) -> tuple[float, float]:
        self.rows = self._entries(avail_w)
        self.width, self.height = avail_w, len(self.rows) * self.row_h + 6
        return self.width, self.height

    def draw(self) -> None:
        c, t = self.canv, self.t
        _, _, cap = fonts.vertical_metrics()
        for r, row in enumerate(self.rows):
            baseline = self.height - (r + 1) * self.row_h + 4
            cy = baseline + cap * self.style.size / 2
            for kind, x in row:
                cx = x + 8
                if kind == "side_a":
                    c.setFillColor(t.color("teal"))
                    c.circle(cx, cy, 4.5, stroke=0, fill=1)
                elif kind == "side_b":
                    c.setFillColor(t.color("ember"))
                    path = c.beginPath()
                    path.moveTo(cx - 5, cy - 4)
                    path.lineTo(cx + 5, cy - 4)
                    path.lineTo(cx, cy + 5)
                    path.close()
                    c.drawPath(path, stroke=0, fill=1)
                elif kind == "target":
                    c.setStrokeColor(t.color("marker"))
                    c.setFillColor(t.color("surface"))
                    c.setLineWidth(2)
                    c.circle(cx, cy, 4.5, stroke=1, fill=1)
                    c.setFillColor(t.color("ink"))
                    c.circle(cx, cy, 1.6, stroke=0, fill=1)
                else:
                    colour = {
                        "primary": "teal",
                        "alternative": "teal",
                        "retreat": "muted",
                        "throwable": "ink",
                        "sight": "muted",
                    }[kind]
                    c.setStrokeColor(t.color(colour))
                    c.setLineWidth(1.2 if kind == "sight" else 2.5)
                    c.setLineCap(1)
                    end = cx + 7
                    if kind in {"alternative", "throwable"}:
                        c.setDash([0.01, 5])
                        end = cx + 3 if kind == "throwable" else end
                    elif kind == "retreat":  # long dashes ending in an arrowhead
                        c.setLineCap(0)
                        c.setDash([4, 2])
                        end = cx + 3
                    elif kind == "sight":
                        c.setDash([4, 3])
                    c.line(cx - 7, cy, end, cy)
                    c.setDash([])
                    if kind == "retreat":
                        c.setFillColor(t.color(colour))
                        path = c.beginPath()
                        path.moveTo(cx + 9, cy)
                        path.lineTo(cx + 3, cy + 3.5)
                        path.lineTo(cx + 3, cy - 3.5)
                        path.close()
                        c.drawPath(path, stroke=0, fill=1)
                    elif kind == "throwable":  # dots ending in a landing ring
                        c.setFillColor(t.color("surface"))
                        c.setLineWidth(1.4)
                        c.circle(cx + 7, cy, 2.6, stroke=1, fill=1)
                c.setFillColor(t.color("ink"))
                c.setFont(self.font, self.style.size)
                c.drawString(x + 22, baseline, LEGEND_TEXT[kind])


class _NumberedCanvas(Canvas):  # type: ignore[misc]
    """Defers page furniture until the page count is known ("Page n of N")."""

    furniture: Any = None

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        # ReportLab's default initial font is Helvetica; start in Archivo so no other font
        # is referenced (or left unembedded) in the PDF.
        if not kwargs.get("initialFontName"):  # platypus passes None explicitly
            kwargs["initialFontName"] = fonts.reportlab_font(400, 100)
        super().__init__(*args, **kwargs)
        self._pages: list[dict[str, Any]] = []

    def showPage(self) -> None:  # noqa: N802 - ReportLab API
        self._pages.append(dict(self.__dict__))
        self._startPage()

    def save(self) -> None:
        total = len(self._pages)
        for state in self._pages:
            self.__dict__.update(state)
            if self.furniture:
                self.furniture(self, self._pageNumber, total)
            super().showPage()
        super().save()


def build_handout(lesson: LessonDocument, path: Path, diagram_png: Path) -> Path:
    t = theme()
    ink, muted = t.color("ink"), t.color("muted")
    eyebrow = _ps("eyebrow", t.print_type("heading-3"), t.color("route"), spaceAfter=6)
    title = _ps("title", t.print_type("display"), ink, spaceAfter=10)
    lede = _ps(
        "lede",
        t.print_type("body").scaled(1.125).weighted(400),
        muted,
        spaceAfter=20,
        rightIndent=MEASURE_INDENT,
    )
    h2 = _ps("h2", t.print_type("heading-2"), ink, spaceBefore=18, spaceAfter=6)
    body = _ps(
        "body", t.print_type("body").weighted(400), ink, spaceAfter=8, rightIndent=MEASURE_INDENT
    )
    caption = _ps(
        "caption",
        t.print_type("small").weighted(450),
        muted,
        spaceBefore=6,
        rightIndent=MEASURE_INDENT,
    )

    story: list[Flowable] = [
        Paragraph(_esc(lesson.module_label), eyebrow),
        Paragraph(
            "<br/>".join(
                _esc(line)
                for line in fonts.wrap_balanced(
                    lesson.lesson_title,
                    title.fontSize,
                    t.print_type("display").weight,
                    t.print_type("display").width,
                    PAGE_W - 2 * MARGIN_X,
                )
            ),
            title,
        ),
        Paragraph(_esc(lesson.summary), lede),
        _RouteList("Learning objectives", lesson.objectives, t, fill=t.color("board")),
    ]
    frame_w = PAGE_W - 2 * MARGIN_X
    key = _Key(legend_kinds(lesson.diagram), t)
    # Within the body measure, leaving room for the key; a key that wraps to a second row
    # takes its height from the figure, so the block is the same height for every board.
    extra_rows = len(key._entries(frame_w)) - 1
    figure_w = frame_w - MEASURE_INDENT - 60 - extra_rows * key.row_h * 16 / 9
    image = Image(str(diagram_png), width=figure_w, height=figure_w * 9 / 16, hAlign="LEFT")
    story += [
        Spacer(0, 14),
        KeepTogether(
            [
                image,
                Spacer(0, 6),
                key,
                Paragraph(
                    f"Figure 1. {_esc(lesson.diagram_caption)} "
                    "Original schematic, not a real map layout.",
                    caption,
                ),
            ]
        ),
    ]
    for section in lesson.sections:
        block: list[Flowable] = [Paragraph(_esc(section.heading), h2)]
        block += [Paragraph(_esc(p), body) for p in section.paragraphs]
        story.append(KeepTogether(block[:2]))
        story.extend(block[2:])
    story += [
        Spacer(0, 18),
        _RouteList(
            "Key takeaways",
            lesson.key_points,
            t,
            numbered=True,
            fill=t.color("route_tint"),
            rule=t.color("route"),
        ),
    ]

    small = t.print_type("caption").weighted(450)
    note_style = _ps("notice", small, muted)
    header_style = t.print_type("small").weighted(450)

    def furniture(c: Canvas, page: int, total: int) -> None:
        c.saveState()
        draw_lockup(c, MARGIN_X, PAGE_H - 40, 15)
        c.setFont(fonts.reportlab_font(header_style.weight, header_style.width), header_style.size)
        c.setFillColor(muted)
        c.drawRightString(PAGE_W - MARGIN_X, PAGE_H - 51, f"Lesson handout · {lesson.course_title}")
        c.setStrokeColor(t.color("grid"))
        c.setLineWidth(0.75)
        c.line(MARGIN_X, PAGE_H - 68, PAGE_W - MARGIN_X, PAGE_H - 68)
        c.line(MARGIN_X, 62, PAGE_W - MARGIN_X, 62)
        c.setFont(fonts.reportlab_font(small.weight, small.width), small.size)
        c.drawRightString(PAGE_W - MARGIN_X, 46, f"Page {page} of {total}")
        if lesson.notice:
            note = Paragraph(_esc(lesson.notice), note_style)
            _, h = note.wrap(PAGE_W - 2 * MARGIN_X - 90, 60)
            note.drawOn(c, MARGIN_X, 46 + small.size - h + 1)
        c.restoreState()

    class _Canvas(_NumberedCanvas):  # type: ignore[misc]
        pass

    _Canvas.furniture = staticmethod(furniture)
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = BaseDocTemplate(
        str(path),
        pagesize=A4,
        title=lesson.lesson_title,
        author="ONEBE",
        subject=lesson.course_title,
        leftMargin=MARGIN_X,
        rightMargin=MARGIN_X,
        topMargin=TOP,
        bottomMargin=BOTTOM,
        invariant=1,
    )
    frame = Frame(
        MARGIN_X,
        BOTTOM,
        frame_w,
        PAGE_H - TOP - BOTTOM,
        id="body",
        leftPadding=0,
        rightPadding=0,
        topPadding=0,
        bottomPadding=0,
    )
    doc.addPageTemplates([PageTemplate(id="page", frames=[frame])])
    doc.build(story, canvasmaker=_Canvas)
    return path
