from __future__ import annotations

import itertools
import json
import re
from pathlib import Path

from onebe_media.paths import palette_path
from onebe_media.theme import (
    PRINT_TYPE_SCALE,
    VIDEO_TYPE_SCALE,
    cubic_bezier,
    load_theme,
    mix,
    theme,
)

SRC = Path(__file__).resolve().parents[1] / "src" / "onebe_media"


def test_base_colours_equal_palette() -> None:
    palette = json.loads(palette_path().read_text(encoding="utf-8"))["colours"]
    base = theme().base
    assert set(base) == set(palette)
    for name, entry in palette.items():
        assert base[name] == entry["hex"].upper(), name


def test_semantic_references_resolve_to_base_colours() -> None:
    t = theme()
    assert t.color("color.diagram.side-a") == t.color("teal")
    assert t.color("color.diagram.side-b") == t.color("ember")
    assert t.color("color.diagram.target") == t.color("marker")
    assert t.color("color.text.default") == t.color("ink")
    assert t.color("color.bg.app") == t.color("board")


def test_type_scale_and_motion_come_from_tokens() -> None:
    t = load_theme()
    display = t.type["display"]
    assert (display.size, display.line_height, display.weight, display.width) == (40, 48, 700, 112)
    assert t.video_type("body").size == 16 * VIDEO_TYPE_SCALE
    assert t.print_type("body").size == 16 * PRINT_TYPE_SCALE
    assert t.durations == {"fast": 0.12, "base": 0.2, "route": 0.4, "spinner": 0.8}
    assert t.easing == (0.2, 0.0, 0.0, 1.0)
    assert t.font_family == "Archivo"


def test_easing_is_monotonic_and_bounded() -> None:
    ease = cubic_bezier(*theme().easing)
    values = [ease(i / 30) for i in range(31)]
    assert values[0] == 0
    assert values[-1] == 1
    assert all(b >= a for a, b in itertools.pairwise(values))


def test_mix_is_flat_blend() -> None:
    assert mix("#FFFFFF", "#000000", 0.5) == "#808080"
    assert mix("#0D6A57", "#0D6A57", 0.3) == "#0D6A57"


def test_no_hard_coded_hex_colours_in_package() -> None:
    hex_colour = re.compile(r"#[0-9A-Fa-f]{6}\b")
    offenders = [
        f"{p.name}:{n}"
        for p in SRC.rglob("*.py")
        for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1)
        if hex_colour.search(line) and p.name != "test_theme.py"
    ]
    assert offenders == []
