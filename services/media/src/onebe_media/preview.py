"""PNG stills of generated PDF files, for review and docs.

Pages are rasterised with PDFium (pypdfium2, a dev dependency), so a still shows the real
file: the handout PDF, and the slide deck PDF written by :mod:`onebe_media.deck_pdf`.
"""

from __future__ import annotations

from pathlib import Path

import pypdfium2 as pdfium


def pdf_page_png(pdf: Path, png: Path, page: int = 0, width_px: int = 1240) -> Path:
    doc = pdfium.PdfDocument(str(pdf))
    try:
        p = doc[page]
        scale = width_px / p.get_width()
        p.render(scale=scale).to_pil().save(png, optimize=True)
    finally:
        doc.close()
    return png


def pdf_pages_png(pdf: Path, out_dir: Path, stem: str, width_px: int = 1920) -> list[Path]:
    """Rasterise every page of ``pdf`` to ``out_dir/{stem}-NN.png``."""
    out_dir.mkdir(parents=True, exist_ok=True)
    pngs: list[Path] = []
    doc = pdfium.PdfDocument(str(pdf))
    try:
        for index in range(len(doc)):
            png = out_dir / f"{stem}-{index + 1:02d}.png"
            page = doc[index]
            page.render(scale=width_px / page.get_width()).to_pil().save(png, optimize=True)
            pngs.append(png)
    finally:
        doc.close()
    return pngs
