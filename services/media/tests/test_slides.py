from __future__ import annotations

from pathlib import Path

from lxml import etree
from pptx import Presentation
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from pptx.oxml.ns import qn
from pptx.util import Pt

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
