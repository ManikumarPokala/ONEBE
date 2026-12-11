"""Worst-case text for layout tests: realistic words in capitals, the widest text a lesson
plausibly contains (Archivo capitals are about a third wider than lower case)."""

from __future__ import annotations

from onebe_media.models import MapPath, Marker, TacticalMap
from onebe_media.samples import DIAGRAM

_CAPS = "MOVE WIDE ACROSS COVERED GROUND, WAIT FOR THE MOMENT AND HOLD THE NEXT ZONE WITH UTILITY. "
_SENTENCE = (
    "Move from cover to cover and choose the longer covered route when the short one is contested. "
)


def _exact(base: str, n: int, pad: str) -> str:
    text = (base * (n // len(base) + 2))[:n].rstrip()
    return text + pad * (n - len(text))


def caps(n: int) -> str:
    """Exactly ``n`` characters of capitals."""
    return _exact(_CAPS, n, "M")


def sentence(n: int) -> str:
    """Exactly ``n`` characters of sentence-case text."""
    return _exact(_SENTENCE, n, "m")


# The sample board plus every other path style and an objective: all eight key entries.
FULL_KEY_BOARD = DIAGRAM.model_copy(
    update={
        "markers": [
            *DIAGRAM.markers,
            Marker(id="objective", at=(0.82, 0.22), role="objective"),
        ],
        "paths": [
            *DIAGRAM.paths,
            MapPath(id="fall_back", style="retreat", points=[(0.4, 0.3), (0.32, 0.5), (0.2, 0.6)]),
            MapPath(
                id="smoke", style="throwable", points=[(0.25, 0.45), (0.36, 0.38), (0.45, 0.45)]
            ),
            MapPath(id="watch", style="line_of_sight", points=[(0.58, 0.62), (0.3, 0.32)]),
        ],
    }
)
assert isinstance(FULL_KEY_BOARD, TacticalMap)
