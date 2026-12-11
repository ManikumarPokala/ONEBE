"""Helpers shared by the PDF tests."""

from __future__ import annotations

from typing import Any

from pypdf import PdfReader


def pdf_fonts(reader: PdfReader) -> dict[str, bool]:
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
