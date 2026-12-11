from __future__ import annotations

from pathlib import Path
from typing import Any

from pypdf import PdfReader

from onebe_media.handout import build_handout
from onebe_media.samples import LESSON


def _fonts(reader: PdfReader) -> dict[str, bool]:
    """BaseFont name -> whether the font program is embedded."""
    found: dict[str, bool] = {}
    for page in reader.pages:
        resources: Any = page["/Resources"].get_object()
        for ref in resources.get("/Font", {}).values():
            font = ref.get_object()
            descriptors = [font]
            if "/DescendantFonts" in font:
                descriptors = [d.get_object() for d in font["/DescendantFonts"]]
            for d in descriptors:
                ref_fd: Any = d.get("/FontDescriptor")
                fd: Any = ref_fd.get_object() if ref_fd else {}
                embedded = any(k in fd for k in ("/FontFile", "/FontFile2", "/FontFile3"))
                found[str(font["/BaseFont"])] = embedded
    return found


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
    fonts = _fonts(reader)
    assert fonts, "no fonts found"
    assert all("Archivo" in name for name in fonts), fonts
    assert all(fonts.values()), "every font must be embedded"
    text = "".join(page.extract_text() for page in reader.pages)
    assert LESSON.lesson_title.split()[0] in text
    assert "Key takeaways" in text
    assert "Learning objectives" in text
    assert "not affiliated" in text  # guardrail 2 notice
    assert "Page 2 of 2" in text
