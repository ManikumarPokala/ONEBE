from __future__ import annotations

from pathlib import Path

from pypdf import PdfReader

from onebe_media.handout import build_handout
from onebe_media.samples import LESSON
from tests.pdf_utils import pdf_fonts


def test_handout_pages_and_embedded_archivo(
    tmp_path: Path, placeholder_assets: dict[str, Path]
) -> None:
    pdf = build_handout(LESSON, tmp_path / "handout.pdf", placeholder_assets["diagram"])
    reader = PdfReader(str(pdf))
    assert len(reader.pages) == 2
    assert (
        reader.pages[0].mediabox.width == 595.2756
        or round(float(reader.pages[0].mediabox.width)) == 595
    )
    fonts = pdf_fonts(reader)
    assert fonts, "no fonts found"
    assert all("Archivo" in name for name in fonts), fonts
    assert all(fonts.values()), "every font must be embedded"
    text = "".join(page.extract_text() for page in reader.pages)
    assert LESSON.lesson_title.split()[0] in text
    assert "Key takeaways" in text
    assert "Learning objectives" in text
    assert "not affiliated" in text  # guardrail 2 notice
    assert "Page 2 of 2" in text
