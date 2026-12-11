"""Layout tests for the video templates at their supported maximums (no rendering).

Every scene is laid out with :func:`compose`, which raises ``LayoutError`` if any text leaves
the side margins, enters the bottom 160 px subtitle band or overlaps other text.
"""

from __future__ import annotations

from collections.abc import Callable

import pytest

from onebe_media.models import (
    LESSON_LABEL_MAX_CHARS,
    NOTICE_MAX_CHARS,
    BulletItem,
    BulletPoints,
    EndCard,
    SceneSpec,
    TitleCard,
)
from onebe_media.samples import DIAGRAM, scene_specs
from onebe_media.video.canvas import LayoutError
from onebe_media.video.scenes import (
    LIST_TESTED_MAXIMUMS,
    SAFE_BOTTOM,
    check_safe_area,
    compose,
    text_boxes,
)
from tests.worst_case import FULL_KEY_BOARD, caps, sentence

TEXTS = pytest.mark.parametrize("text", [caps, sentence], ids=["caps", "sentence"])


def _bullets(text: Callable[[int], str], count: int, chars: int) -> BulletPoints:
    return BulletPoints(
        heading=text(100),
        items=[BulletItem(id=f"item_{i}", text=text(chars)) for i in range(count)],
    )


def _assert_safe(spec: SceneSpec) -> None:
    comp = compose(spec)  # raises on any violation
    boxes = text_boxes(comp)
    assert boxes
    floor = 1080 - 40 if spec.template == "end_card" else SAFE_BOTTOM
    assert max(b[4] for b in boxes) <= floor + 1
    assert min(b[1] for b in boxes) >= 140
    assert max(b[3] for b in boxes) <= 1920 - 140


def test_sample_scenes_pass_the_safe_area_check() -> None:
    for spec in scene_specs():
        _assert_safe(spec)


@TEXTS
@pytest.mark.parametrize("template", ["objectives", "key_points"])
@pytest.mark.parametrize(("count", "chars"), LIST_TESTED_MAXIMUMS)
def test_list_scenes_fit_their_tested_maximums(
    template: str, count: int, chars: int, text: Callable[[int], str]
) -> None:
    spec = SceneSpec(
        id="s",
        template=template,  # type: ignore[arg-type]
        visual=_bullets(text, count, chars),
        lesson_label=text(LESSON_LABEL_MAX_CHARS),
    )
    _assert_safe(spec)


@pytest.mark.parametrize("template", ["objectives", "key_points"])
def test_list_scenes_raise_instead_of_clipping_at_the_contract_maximum(template: str) -> None:
    # The contract allows 6 items of 120 characters; in capitals that cannot fit legibly
    # above the subtitle band, so the template must refuse it, never clip it.
    spec = SceneSpec(
        id="s",
        template=template,  # type: ignore[arg-type]
        visual=_bullets(caps, 6, 120),
    )
    with pytest.raises(LayoutError, match="subtitle band"):
        compose(spec)


@TEXTS
def test_title_card_fits_the_contract_maximum(text: Callable[[int], str]) -> None:
    spec = SceneSpec(
        id="t",
        template="title_card",
        visual=TitleCard(title=text(100), subtitle=text(160)),
        lesson_label=text(LESSON_LABEL_MAX_CHARS),
    )
    _assert_safe(spec)


@TEXTS
def test_tactical_map_fits_the_longest_title(text: Callable[[int], str]) -> None:
    spec = SceneSpec(
        id="m",
        template="tactical_map",
        visual=DIAGRAM.model_copy(update={"title": text(100)}),
        lesson_label=text(LESSON_LABEL_MAX_CHARS),
    )
    _assert_safe(spec)


@TEXTS
def test_tactical_map_fits_all_eight_key_entries(text: Callable[[int], str]) -> None:
    spec = SceneSpec(
        id="m",
        template="tactical_map",
        visual=FULL_KEY_BOARD.model_copy(update={"title": text(100)}),
        lesson_label=text(LESSON_LABEL_MAX_CHARS),
    )
    _assert_safe(spec)


@TEXTS
def test_end_card_fits_its_maximum(text: Callable[[int], str]) -> None:
    spec = SceneSpec(
        id="e",
        template="end_card",
        visual=EndCard(heading=text(80), next_up=text(120), notice=text(NOTICE_MAX_CHARS)),
    )
    _assert_safe(spec)


def test_safe_area_check_catches_text_in_the_subtitle_band() -> None:
    spec = scene_specs()[1]
    comp = compose(spec)
    comp.static.shift((0.0, -2.0, 0.0))  # 270 px down: the list runs into the band
    with pytest.raises(LayoutError, match="safe area"):
        check_safe_area(spec, comp)


def test_a_word_wider_than_the_frame_raises() -> None:
    spec = SceneSpec(id="t", template="title_card", visual=TitleCard(title="W" * 100))
    with pytest.raises(LayoutError):
        compose(spec)
