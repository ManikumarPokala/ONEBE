from __future__ import annotations

import itertools
import re

import pytest

from onebe_media.models import CueTiming
from onebe_media.video.assemble import cues_from_segments, webvtt

TIMING = re.compile(r"^(\d{2}):(\d{2}):(\d{2})\.(\d{3}) --> (\d{2}):(\d{2}):(\d{2})\.(\d{3})$")


def parse_vtt(text: str) -> list[tuple[float, float, str]]:
    """A strict reader for the subset we write: header, then numbered cue blocks."""
    blocks = text.strip("\n").split("\n\n")
    assert blocks[0] == "WEBVTT"
    cues = []
    for block in blocks[1:]:
        lines = block.split("\n")
        assert lines[0].isdigit()
        match = TIMING.match(lines[1])
        assert match, lines[1]
        g = [int(v) for v in match.groups()]
        start = g[0] * 3600 + g[1] * 60 + g[2] + g[3] / 1000
        end = g[4] * 3600 + g[5] * 60 + g[6] + g[7] / 1000
        cues.append((start, end, "\n".join(lines[2:])))
    return cues


def test_cues_follow_segment_durations_and_pauses() -> None:
    cues = cues_from_segments(
        [("One.", 1.5, 250), ("Two.", 2.0, 400), ("Three.", 1.0, 0)], offset_s=0.5
    )
    assert [(c.start_s, c.end_s) for c in cues] == [(0.5, 2.0), (2.25, 4.25), (4.65, 5.65)]


def test_vtt_parses_with_cues_in_order() -> None:
    cues = cues_from_segments(
        [("First line.", 2.4, 400), ("Second --> line.", 3.1, 200), ("Third.", 61.2, 0)]
    )
    parsed = parse_vtt(webvtt(cues))
    assert len(parsed) == 3
    assert all(start < end for start, end, _ in parsed)
    assert all(a[1] <= b[0] for a, b in itertools.pairwise(parsed))
    assert "-->" not in parsed[1][2]
    assert parsed[2][1] == pytest.approx(2.4 + 0.4 + 3.1 + 0.2 + 61.2)


def test_overlapping_cues_are_rejected() -> None:
    cues = [CueTiming(start_s=0, end_s=2, text="a"), CueTiming(start_s=1, end_s=3, text="b")]
    with pytest.raises(ValueError, match="starts before"):
        webvtt(cues)


def test_cue_text_escapes_markup_characters() -> None:
    doc = webvtt([CueTiming(start_s=0, end_s=1, text="Rotate in under <5 s & hold --> zone")])
    payload = doc.splitlines()[4]
    assert payload == "Rotate in under &lt;5 s &amp; hold --&gt; zone"
    assert "<" not in payload
    assert "-->" not in payload
