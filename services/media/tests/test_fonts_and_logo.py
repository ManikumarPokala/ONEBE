from __future__ import annotations

import hashlib
import re

from fontTools.ttLib import TTFont

from onebe_media import fonts, logo
from onebe_media.paths import archivo_variable_ttf

# The reviewed upstream file (google/fonts commit 6c70c829). Changing the font means changing
# this constant and the provenance README together, in a reviewed PR.
ARCHIVO_SHA256 = "0e094a7d3c7c4c25cf1310c4b30014f1dae9332220b1c2c88f4fa996f0b05053"


def test_variable_ttf_matches_the_pinned_and_recorded_sha256() -> None:
    readme = (archivo_variable_ttf().parent / "README.md").read_text(encoding="utf-8")
    recorded = re.search(r"sha256[^0-9a-f]*([0-9a-f]{64})", readme)
    assert recorded, "README.md must record the TTF's sha256"
    actual = hashlib.sha256(archivo_variable_ttf().read_bytes()).hexdigest()
    assert actual == ARCHIVO_SHA256
    assert recorded.group(1) == ARCHIVO_SHA256


def test_variable_ttf_is_archivo_under_ofl() -> None:
    font = TTFont(archivo_variable_ttf())
    names = font["name"]
    assert names.getDebugName(16) == "Archivo"
    assert "Open Font License" in (names.getDebugName(13) or "")
    assert {a.axisTag for a in font["fvar"].axes} == {"wght", "wdth"}


def test_static_instance_is_named_archivo() -> None:
    path = fonts.static_instance(650, 106)
    font = TTFont(path)
    assert font["name"].getDebugName(1) == "Archivo"
    assert font["name"].getDebugName(6).startswith("Archivo-")
    assert "fvar" not in font
    assert font["OS/2"].usWeightClass == 650


def test_wrap_and_balance() -> None:
    text = "Rotating early into the next zone"
    greedy = fonts.wrap(text, 40, 700, 112, 620)
    balanced = fonts.wrap_balanced(text, 40, 700, 112, 620)
    assert len(greedy) == len(balanced) == 2
    assert " ".join(balanced) == text
    widths = [fonts.text_width(line, 40, 700, 112) for line in balanced]
    assert max(widths) <= 620


def test_lockup_geometry_comes_from_generated_svg() -> None:
    lock = logo.lockup("stacked", "full")
    roles = [s.role for s in lock.shapes]
    assert roles.count("route") == 1
    assert {"origin", "target_ring", "target_dot"} <= set(roles)
    assert roles.count("letter") == 5  # O N E B E, drawn, not typeset
    route = next(s for s in lock.shapes if s.role == "route")
    assert route.segments[0][0] == "M"
    assert route.stroke_width > 0
