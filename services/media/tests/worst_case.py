"""Worst-case text for layout tests: realistic words in capitals, the widest text a lesson
plausibly contains (Archivo capitals are about a third wider than lower case)."""

from __future__ import annotations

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
