from __future__ import annotations

import re
import zipfile
from pathlib import Path

import pytest
from lxml import etree
from pptx import Presentation
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from pptx.oxml.ns import qn
from pptx.util import Pt
from pydantic import ValidationError

from onebe_media.models import (
    EYEBROW_MAX_CHARS,
    SUBTITLE_MAX_CHARS,
    TITLE_MAX_CHARS,
    Deck,
    TitleSlide,
)
from onebe_media.preview import pptx_to_pngs
from onebe_media.samples import deck
from onebe_media.slides import build_deck


def _build(tmp_path: Path, assets: dict[str, Path]) -> Path:
    return build_deck(deck(), tmp_path / "deck.pptx", assets)


def test_deck_opens_with_expected_slides(
    tmp_path: Path, placeholder_assets: dict[str, Path]
) -> None:
    prs = Presentation(str(_build(tmp_path, placeholder_assets)))
    assert len(prs.slides) == len(deck().slides) == 8
    assert (prs.slide_width, prs.slide_height) == (Pt(960), Pt(540))  # 16:9


def test_every_font_is_archivo(tmp_path: Path, placeholder_assets: dict[str, Path]) -> None:
    prs = Presentation(str(_build(tmp_path, placeholder_assets)))
    names = set()
    runs = 0
    for slide in prs.slides:
        frames = [s.text_frame for s in slide.shapes if s.has_text_frame]
        if slide.has_notes_slide:
            frames.append(slide.notes_slide.notes_text_frame)
        for frame in frames:
            for para in frame.paragraphs:
                for run in para.runs:
                    runs += 1
                    names.add(run.font.name)
    assert runs > 40
    assert names == {"Archivo"}
    theme = etree.fromstring(prs.slide_master.part.part_related_by(RT.THEME).blob)
    typefaces = {
        el.get("typeface")
        for tag in ("a:majorFont", "a:minorFont")
        for font in theme.iter(qn(tag))
        for el in font.findall(qn("a:latin"))
    }
    assert typefaces == {"Archivo"}


def test_quiz_answer_is_only_in_speaker_notes(
    tmp_path: Path, placeholder_assets: dict[str, Path]
) -> None:
    prs = Presentation(str(_build(tmp_path, placeholder_assets)))
    quiz = prs.slides[5]
    on_slide = " ".join(s.text_frame.text for s in quiz.shapes if s.has_text_frame)
    assert "Answer:" not in on_slide
    assert quiz.notes_slide.notes_text_frame.text.startswith("Answer: B.")


def test_no_emoji_or_placeholder_text(tmp_path: Path, placeholder_assets: dict[str, Path]) -> None:
    prs = Presentation(str(_build(tmp_path, placeholder_assets)))
    text = " ".join(
        s.text_frame.text for slide in prs.slides for s in slide.shapes if s.has_text_frame
    )
    assert not any(ord(ch) > 0x2FFF for ch in text)
    assert "lorem" not in text.lower()
    assert "click to" not in text.lower()


# --- Line breaks, control characters and geometry ----------------------------------------
CONTROL = re.compile(r"_x[0-9A-Fa-f]{4}_|[\x00-\x08\x0b\x0c\x0e-\x1f]")
LONG_TITLE = (
    "Understanding advanced rotational positioning, information management and utility timings"
    " in squads."
)
LONG_SUBTITLE = (
    "A complete walkthrough of how experienced squads read the next zone, choose covered routes,"
    " share information early and arrive together with utility to hold it."
)
LONG_EYEBROW = "Module 12 · Lesson 14 · Advanced rotations for the late zone"


def _xml_parts(pptx: Path) -> dict[str, str]:
    with zipfile.ZipFile(pptx) as archive:
        return {
            name: archive.read(name).decode("utf-8")
            for name in archive.namelist()
            if name.endswith(".xml") and name.startswith("ppt/")
        }


def _boxes(slide: object) -> list[tuple[str, float, float, float, float]]:
    out = []
    for shape in slide.shapes:  # type: ignore[attr-defined]
        if shape.has_text_frame and shape.text_frame.text.strip():
            out.append(
                (
                    shape.text_frame.text[:30],
                    shape.left / 12700,
                    shape.top / 12700,
                    (shape.left + shape.width) / 12700,
                    (shape.top + shape.height) / 12700,
                )
            )
    return out


def _assert_no_overlap(slide: object, label: str) -> None:
    boxes = _boxes(slide)
    for i, a in enumerate(boxes):
        assert min(a[1], a[2]) >= 0, (label, a)
        assert a[3] <= 960, (label, a)
        assert a[4] <= 540, (label, a)
        for b in boxes[i + 1 :]:
            overlap = a[1] < b[3] and b[1] < a[3] and a[2] < b[4] and b[2] < a[4]
            assert not overlap, f"{label}: {a[0]!r} overlaps {b[0]!r}"


def test_no_control_characters_in_any_part(
    tmp_path: Path, placeholder_assets: dict[str, Path]
) -> None:
    parts = _xml_parts(_build(tmp_path, placeholder_assets))
    assert any(name.startswith("ppt/slides/slide") for name in parts)
    bad = {name: CONTROL.findall(xml) for name, xml in parts.items() if CONTROL.search(xml)}
    assert bad == {}


def test_balanced_line_breaks_are_real_a_br(
    tmp_path: Path, placeholder_assets: dict[str, Path]
) -> None:
    pptx = _build(tmp_path, placeholder_assets)
    slide1 = _xml_parts(pptx)["ppt/slides/slide1.xml"]
    assert "<a:br/>" in slide1 or "<a:br>" in slide1
    title = next(
        s
        for s in Presentation(str(pptx)).slides[0].shapes
        if s.has_text_frame and s.text_frame.text.startswith("Rotating")
    )
    para = title.text_frame.paragraphs[0]
    assert para.text == "Rotating early\vinto the next zone"  # python-pptx reads a:br as \v
    assert all("\v" not in run.text for run in para.runs)


def test_sample_deck_has_no_overlapping_text(
    tmp_path: Path, placeholder_assets: dict[str, Path]
) -> None:
    prs = Presentation(str(_build(tmp_path, placeholder_assets)))
    for number, slide in enumerate(prs.slides, start=1):
        _assert_no_overlap(slide, f"slide {number}")


@pytest.mark.parametrize("subtitle", [LONG_SUBTITLE, None])
def test_title_slide_fits_the_longest_supported_text(
    tmp_path: Path, placeholder_assets: dict[str, Path], subtitle: str | None
) -> None:
    assert len(LONG_TITLE) == TITLE_MAX_CHARS
    assert len(LONG_SUBTITLE) == SUBTITLE_MAX_CHARS
    assert len(LONG_EYEBROW) == EYEBROW_MAX_CHARS
    spec = Deck(
        title="t",
        footer="f",
        slides=[TitleSlide(title=LONG_TITLE, subtitle=subtitle, eyebrow=LONG_EYEBROW)],
    )
    slide = Presentation(str(build_deck(spec, tmp_path / "long.pptx", placeholder_assets))).slides[
        0
    ]
    _assert_no_overlap(slide, "title slide")
    boxes = _boxes(slide)
    lockup_bottom = 48 + 112 * 96 / 480  # the placeholder lockup is 480x96 px at 112 pt wide
    assert min(b[2] for b in boxes) >= lockup_bottom
    assert max(b[4] for b in boxes) <= 540 - 48
    assert max(b[3] for b in boxes) <= 624  # never onto the route-green panel


def test_too_long_title_is_rejected() -> None:
    with pytest.raises(ValidationError):
        TitleSlide(title="x" * (TITLE_MAX_CHARS + 1))


def test_preview_sets_the_longest_title_inside_its_boxes(
    tmp_path: Path, placeholder_assets: dict[str, Path]
) -> None:
    # pptx_to_pngs raises if any paragraph needs more lines than its box reserved.
    spec = Deck(
        title="t",
        footer="f",
        slides=[TitleSlide(title=LONG_TITLE, subtitle=LONG_SUBTITLE, eyebrow=LONG_EYEBROW)],
    )
    pptx = build_deck(spec, tmp_path / "long.pptx", placeholder_assets)
    assert len(pptx_to_pngs(pptx, tmp_path / "png", width_px=480)) == 1
    assert (
        len(pptx_to_pngs(_build(tmp_path, placeholder_assets), tmp_path / "png2", width_px=480))
        == 8
    )


def test_preview_rejects_text_that_overflows_its_box(
    tmp_path: Path, placeholder_assets: dict[str, Path]
) -> None:
    pptx = _build(tmp_path, placeholder_assets)
    prs = Presentation(str(pptx))
    shape = next(s for s in prs.slides[0].shapes if s.has_text_frame and "\v" in s.text_frame.text)
    shape.height = 12700 * 40  # 40 pt: room for one line of a two-line title
    prs.save(str(tmp_path / "squashed.pptx"))
    with pytest.raises(ValueError, match="overflows"):
        pptx_to_pngs(tmp_path / "squashed.pptx", tmp_path / "png3", width_px=480)
