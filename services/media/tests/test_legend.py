"""The tactics-board key: the same entries in every medium, including the edge cases."""

from __future__ import annotations

from onebe_media.legend import legend_kinds, primary_chain
from onebe_media.models import MapPath, Marker, TacticalMap
from tests.worst_case import FULL_KEY_BOARD


def _map(paths: list[MapPath], markers: list[Marker] | None = None) -> TacticalMap:
    return TacticalMap(zones=[], markers=markers or [], paths=paths)


def test_unchained_movement_is_an_alternative_route() -> None:
    data = _map(
        [
            MapPath(id="a", points=[(0.1, 0.1), (0.5, 0.1)], style="movement"),
            MapPath(id="b", points=[(0.1, 0.9), (0.5, 0.9)], style="movement"),
        ]
    )
    assert [p.id for p in primary_chain(data.paths)] == ["a"]
    assert legend_kinds(data) == ["primary", "alternative", "target"]


def test_a_continuing_movement_path_joins_the_primary_route() -> None:
    data = _map(
        [
            MapPath(id="a", points=[(0.1, 0.1), (0.5, 0.1)], style="movement"),
            MapPath(id="b", points=[(0.5, 0.1), (0.5, 0.6)], style="movement"),
        ]
    )
    assert [p.id for p in primary_chain(data.paths)] == ["a", "b"]
    assert "alternative" not in legend_kinds(data)


def test_line_of_sight_alone_is_not_a_route_and_gets_no_target() -> None:
    data = _map([MapPath(id="s", points=[(0.1, 0.1), (0.9, 0.9)], style="line_of_sight")])
    assert primary_chain(data.paths) == []
    assert legend_kinds(data) == ["sight"]


def test_retreat_and_throwable_have_their_own_entries() -> None:
    data = _map(
        [
            MapPath(id="r", points=[(0.1, 0.1), (0.9, 0.1)], style="retreat"),
            MapPath(id="g", points=[(0.1, 0.5), (0.4, 0.5)], style="throwable"),
        ],
        [Marker(id="o", at=(0.9, 0.1), role="objective")],
    )
    assert legend_kinds(data) == ["retreat", "throwable", "target"]


def test_the_full_key_board_has_all_eight_entries() -> None:
    assert legend_kinds(FULL_KEY_BOARD) == [
        "side_a",
        "side_b",
        "primary",
        "alternative",
        "retreat",
        "throwable",
        "sight",
        "target",
    ]
