from __future__ import annotations

import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator
from pydantic import ValidationError
from referencing import Registry, Resource

from onebe_media.models import BulletPoints, SceneSpec, TitleCard, scene_from_storyboard
from onebe_media.paths import repo_root
from onebe_media.samples import DIAGRAM, scene_specs

CONTRACTS = repo_root() / "contracts"


def _registry() -> Registry:
    resources = []
    for path in (CONTRACTS / "schemas").glob("*.json"):
        resources.append((path.name, Resource.from_contents(json.loads(path.read_text()))))
    return Registry().with_resources(resources)


def _validator(definition: str) -> Draft202012Validator:
    schema = {"$ref": f"storyboard-scene.schema.json#/$defs/{definition}"}
    return Draft202012Validator(schema, registry=_registry())


def test_contract_example_builds_a_scene() -> None:
    example = json.loads(
        (CONTRACTS / "examples/valid/storyboard-scene.tactical-map.json").read_text()
    )
    spec = scene_from_storyboard(example, lesson_label="Module 1 · Lesson 2")
    assert spec.template == "tactical_map"
    assert spec.duration_s == example["target_seconds"]


@pytest.mark.parametrize(
    ("template", "definition"),
    [
        ("title_card", "titleCard"),
        ("objectives", "bulletPoints"),
        ("tactical_map", "tacticalMap"),
        ("key_points", "bulletPoints"),
    ],
)
def test_sample_visuals_validate_against_the_contract(template: str, definition: str) -> None:
    spec = next(s for s in scene_specs() if s.template == template)
    data = json.loads(spec.visual.model_dump_json(exclude_none=True))
    errors = list(_validator(definition).iter_errors(data))
    assert errors == []


def test_diagram_sample_validates() -> None:
    data = json.loads(DIAGRAM.model_dump_json(exclude_none=True))
    assert list(_validator("tacticalMap").iter_errors(data)) == []


def test_template_and_visual_must_match() -> None:
    with pytest.raises(ValidationError):
        SceneSpec(id="x", template="tactical_map", visual=TitleCard(title="Hello"))


def test_bullet_limits_follow_contract() -> None:
    items = [{"id": f"i{n}", "text": "Point"} for n in range(7)]
    with pytest.raises(ValidationError):
        BulletPoints(heading="Too many", items=items)  # type: ignore[arg-type]


def test_unsupported_storyboard_kind_is_explicit() -> None:
    scene = {"order": 1, "visual": {"kind": "unknown_kind"}}
    with pytest.raises(NotImplementedError):
        scene_from_storyboard(scene)


def test_repo_root_found() -> None:
    assert (repo_root() / "design" / "tokens" / "tokens.json").is_file()
    assert Path(__file__).is_relative_to(repo_root())
