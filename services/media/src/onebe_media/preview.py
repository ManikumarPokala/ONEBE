"""PNG previews of generated PPTX and PDF files, for review stills and docs.

* PDF pages are rasterised with PDFium (pypdfium2), so the PNG shows the real file.
* PPTX has no free renderer on the build machines (LibreOffice is not part of the stack),
  so :func:`pptx_to_pngs` reads the generated PPTX back with python-pptx and redraws the
  subset of features the deck template uses (solid shapes, lines, text boxes, pictures)
  with ReportLab and Archivo, then rasterises that. It reflects the file's real geometry,
  colours and text; line breaks can differ slightly from PowerPoint's own text engine.
"""

from __future__ import annotations

import io
from pathlib import Path
from typing import Any

import pypdfium2 as pdfium
from pptx import Presentation
from pptx.enum.dml import MSO_FILL, MSO_LINE_DASH_STYLE
from pptx.enum.shapes import MSO_SHAPE, MSO_SHAPE_TYPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

from onebe_media import fonts

EMU_PER_PT = 12700


def pdf_page_png(pdf: Path, png: Path, page: int = 0, width_px: int = 1240) -> Path:
    doc = pdfium.PdfDocument(str(pdf))
    try:
        p = doc[page]
        scale = width_px / p.get_width()
        p.render(scale=scale).to_pil().save(png, optimize=True)
    finally:
        doc.close()
    return png


def _pt(emu: int | None) -> float:
    return (emu or 0) / EMU_PER_PT


def _hex(rgb: Any) -> str:
    return f"#{rgb}"


def _fill_of(fill: Any) -> str | None:
    if fill.type == MSO_FILL.SOLID:
        return _hex(fill.fore_color.rgb)
    return None


def _line_of(shape: Any) -> tuple[str | None, float]:
    line = shape.line
    if line.fill.type == MSO_FILL.SOLID:
        return _hex(line.color.rgb), _pt(line.width)
    return None, 0.0


def _draw_text(c: Canvas, shape: Any, height: float) -> None:
    frame = shape.text_frame
    x, y = _pt(shape.left), _pt(shape.top)
    w, h = _pt(shape.width), _pt(shape.height)
    ascent, descent, _ = fonts.vertical_metrics()
    laid: list[tuple[str, str, float, float, str, PP_ALIGN | None]] = []
    for para in frame.paragraphs:
        runs = para.runs
        if not runs:
            continue
        font = runs[0].font
        size = font.size.pt if font.size else 18.0
        spacing = para.line_spacing.pt if hasattr(para.line_spacing, "pt") else size * 1.2
        name = fonts.reportlab_font(700 if font.bold else 400, 100)
        colour = _hex(font.color.rgb)
        for piece in para.text.split("\v"):  # "\v" is an explicit line break (a:br)
            for line in fonts.wrap(piece, size, 700 if font.bold else 400, 100, w + 0.5):
                laid.append((line, name, size, spacing, colour, para.alignment))
    total = sum(item[3] for item in laid)
    # The template reserved fewer lines than the text needs (a single centred line, such as
    # a quiz letter in its badge, may sit in a box tighter than its line pitch).
    if len(laid) > 1 and total > h + 0.5:
        raise ValueError(f"text overflows its box ({total:.1f} > {h:.1f} pt): {frame.text[:40]!r}")
    top = y
    if frame.vertical_anchor == MSO_ANCHOR.MIDDLE:
        top = y + (h - total) / 2
    elif frame.vertical_anchor == MSO_ANCHOR.BOTTOM:
        top = y + h - total
    for line, name, size, spacing, colour, align in laid:
        baseline = top + (spacing - (ascent + descent) * size) / 2 + ascent * size
        c.setFillColor(colour)
        c.setFont(name, size)
        if align == PP_ALIGN.CENTER:
            c.drawCentredString(x + w / 2, height - baseline, line)
        elif align == PP_ALIGN.RIGHT:
            c.drawRightString(x + w, height - baseline, line)
        else:
            c.drawString(x, height - baseline, line)
        top += spacing


def _draw_shape(c: Canvas, shape: Any, height: float) -> None:
    kind = shape.shape_type
    if kind == MSO_SHAPE_TYPE.PICTURE:
        image = ImageReader(io.BytesIO(shape.image.blob))
        x, y = _pt(shape.left), _pt(shape.top)
        w, h = _pt(shape.width), _pt(shape.height)
        c.drawImage(image, x, height - y - h, w, h, mask="auto")
        return
    if kind == MSO_SHAPE_TYPE.LINE:
        colour, width = _line_of(shape)
        if not colour:
            return
        c.setStrokeColor(colour)
        c.setLineWidth(width)
        ln = shape.line._get_or_add_ln()
        c.setLineCap(1 if ln.get("cap") == "rnd" else 0)
        dotted = shape.line.dash_style == MSO_LINE_DASH_STYLE.ROUND_DOT
        c.setDash([0.01, width * 2] if dotted else [])
        c.line(
            _pt(shape.begin_x),
            height - _pt(shape.begin_y),
            _pt(shape.end_x),
            height - _pt(shape.end_y),
        )
        c.setDash([])
        return
    if kind == MSO_SHAPE_TYPE.AUTO_SHAPE:
        x, y = _pt(shape.left), _pt(shape.top)
        w, h = _pt(shape.width), _pt(shape.height)
        fill = _fill_of(shape.fill)
        stroke, width = _line_of(shape)
        if fill:
            c.setFillColor(fill)
        if stroke:
            c.setStrokeColor(stroke)
            c.setLineWidth(width)
        auto = shape.auto_shape_type
        by = height - y - h
        args = {"stroke": 1 if stroke else 0, "fill": 1 if fill else 0}
        if auto == MSO_SHAPE.OVAL:
            c.ellipse(x, by, x + w, by + h, **args)
        elif auto == MSO_SHAPE.ROUNDED_RECTANGLE:
            radius = shape.adjustments[0] * min(w, h)
            c.roundRect(x, by, w, h, radius, **args)
        elif auto == MSO_SHAPE.ISOSCELES_TRIANGLE:
            path = c.beginPath()
            path.moveTo(x + w / 2, by + h)
            path.lineTo(x + w, by)
            path.lineTo(x, by)
            path.close()
            c.drawPath(path, **args)
        else:
            c.rect(x, by, w, h, **args)
    if getattr(shape, "has_text_frame", False) and shape.text_frame.text.strip():
        _draw_text(c, shape, height)


def pptx_to_pngs(
    pptx: Path, out_dir: Path, stem: str = "slide", width_px: int = 1920
) -> list[Path]:
    prs = Presentation(str(pptx))
    width, height = _pt(prs.slide_width), _pt(prs.slide_height)
    out_dir.mkdir(parents=True, exist_ok=True)
    buffer = io.BytesIO()
    c = Canvas(buffer, pagesize=(width, height))
    for slide in prs.slides:
        bg = _fill_of(slide.background.fill)
        if bg:
            c.setFillColor(bg)
            c.rect(0, 0, width, height, stroke=0, fill=1)
        for shape in slide.shapes:
            _draw_shape(c, shape, height)
        c.showPage()
    c.save()
    pngs: list[Path] = []
    doc = pdfium.PdfDocument(buffer.getvalue())
    try:
        for index in range(len(doc)):
            png = out_dir / f"{stem}-{index + 1:02d}.png"
            page = doc[index]
            page.render(scale=width_px / page.get_width()).to_pil().save(png, optimize=True)
            pngs.append(png)
    finally:
        doc.close()
    return pngs
