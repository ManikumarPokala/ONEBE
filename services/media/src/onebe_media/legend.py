"""What a tactics board shows and how its key reads, shared by video, slides and handout.

Pure data (no drawing), so every medium lists the same key for the same board:

* the **primary route** is the first ``movement`` path (or, failing that, the first
  ``rotation`` path) plus the paths of the same style that continue it end to start. It is
  drawn solid and ends at the target ring. A board with neither style has no primary route
  and no target ring;
* every other ``movement`` or ``rotation`` path is an **alternative route**, dotted teal;
* ``retreat`` (long muted dashes ending in an arrowhead), ``throwable`` (dotted ink ending in
  a landing ring) and ``line_of_sight`` (short thin muted dashes) each have their own key
  entry. They differ by pattern and end marker, not only by colour, so the difference
  survives greyscale print and colour-vision deficiency.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

from onebe_media.models import MapPath, TacticalMap

CHAIN_EPSILON = 0.02  # normalised distance at which one path continues another
ROUTE_STYLES = ("movement", "rotation")

LEGEND_TEXT = {
    "side_a": "Side A",
    "side_b": "Side B",
    "primary": "Primary route",
    "alternative": "Alternative route",
    "retreat": "Retreat",
    "throwable": "Throwable",
    "sight": "Line of sight",
    "target": "Target",
}


def primary_chain(paths: Sequence[MapPath]) -> list[MapPath]:
    """The primary route's paths, in order (empty if there is no route-style path)."""
    for style in ROUTE_STYLES:
        candidates = [p for p in paths if p.style == style]
        if candidates:
            break
    else:
        return []
    chain = [candidates[0]]
    remaining = candidates[1:]
    while True:
        end = chain[-1].points[-1]
        follow = next((p for p in remaining if math.dist(p.points[0], end) <= CHAIN_EPSILON), None)
        if follow is None:
            return chain
        chain.append(follow)
        remaining.remove(follow)


def legend_kinds(data: TacticalMap) -> list[str]:
    """The key entries for ``data``, in display order."""
    roles = {m.role for m in data.markers}
    chain_ids = {p.id for p in primary_chain(data.paths)}
    others = [p for p in data.paths if p.id not in chain_ids]
    styles = {p.style for p in others}
    kinds = []
    if "ally" in roles:
        kinds.append("side_a")
    if "enemy" in roles:
        kinds.append("side_b")
    if chain_ids:
        kinds.append("primary")
    if styles & set(ROUTE_STYLES):
        kinds.append("alternative")
    if "retreat" in styles:
        kinds.append("retreat")
    if "throwable" in styles:
        kinds.append("throwable")
    if "line_of_sight" in styles:
        kinds.append("sight")
    if chain_ids or "objective" in roles:
        kinds.append("target")
    return kinds
