"""Contract tests: every schema is valid JSON Schema 2020-12, every valid example
passes, every invalid example fails, and the OpenAPI draft is a valid 3.1 document.

Example files are named `<schema-name>.<case>.json` and validate against
`schemas/<schema-name>.schema.json`.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml
from jsonschema import Draft202012Validator, FormatChecker
from openapi_spec_validator import validate
from openapi_spec_validator.readers import read_from_filename
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT202012

ROOT = Path(__file__).resolve().parents[1]
SCHEMAS = ROOT / "schemas"
EXAMPLES = ROOT / "examples"
REQUIRED_SCHEMAS = {
    "common",
    "course-input",
    "course-plan",
    "course",
    "game-pack",
    "lesson",
    "assessment-item",
    "storyboard-scene",
    "qa-report",
    "export-manifest",
}


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _registry() -> Registry:
    """Schemas are registered by bare file name (schema-to-schema refs) and by
    `schemas/<file>` and `./schemas/<file>` (refs from openapi.yaml)."""
    resources = []
    for p in SCHEMAS.glob("*.schema.json"):
        resource = Resource.from_contents(_load(p), default_specification=DRAFT202012)
        resources += [(p.name, resource), (f"schemas/{p.name}", resource), (f"./schemas/{p.name}", resource)]
    return Registry().with_resources(resources)


REGISTRY = _registry()


def _validator(schema_name: str) -> Draft202012Validator:
    schema = _load(SCHEMAS / f"{schema_name}.schema.json")
    return Draft202012Validator(schema, registry=REGISTRY, format_checker=FormatChecker())


def _examples(kind: str) -> list[Path]:
    return sorted((EXAMPLES / kind).glob("*.json"))


def _schema_name(example: Path) -> str:
    return example.name.split(".", 1)[0]


def test_required_schemas_exist() -> None:
    present = {p.name.removesuffix(".schema.json") for p in SCHEMAS.glob("*.schema.json")}
    assert REQUIRED_SCHEMAS <= present, f"missing: {REQUIRED_SCHEMAS - present}"


@pytest.mark.parametrize("path", sorted(SCHEMAS.glob("*.schema.json")), ids=lambda p: p.name)
def test_schema_is_valid_2020_12(path: Path) -> None:
    schema = _load(path)
    assert schema.get("$schema") == "https://json-schema.org/draft/2020-12/schema"
    Draft202012Validator.check_schema(schema)


@pytest.mark.parametrize("name", sorted(REQUIRED_SCHEMAS - {"common"}))
def test_every_schema_has_a_valid_example(name: str) -> None:
    assert any(_schema_name(p) == name for p in _examples("valid")), f"no valid example for {name}"


@pytest.mark.parametrize("path", _examples("valid"), ids=lambda p: p.name)
def test_valid_examples_pass(path: Path) -> None:
    errors = sorted(_validator(_schema_name(path)).iter_errors(_load(path)), key=str)
    assert not errors, "\n".join(f"{list(e.absolute_path)}: {e.message}" for e in errors)


# Each invalid example must fail for exactly one stated reason: (keyword, JSON path).
EXPECTED_FAILURES: dict[str, tuple[str, str]] = {
    "assessment-item.assignment-with-stem.json": ("not", "$.stem"),
    "assessment-item.mcq-no-correct.json": ("contains", "$.options"),
    "assessment-item.mcq-two-correct.json": ("maxContains", "$.options"),
    "assessment-item.no-objective.json": ("minItems", "$.objective_ids"),
    "course-input.bad-skill-level.json": ("enum", "$.skill_level"),
    "course-input.blank-topic.json": ("pattern", "$.topic"),
    "course-input.duplicate-objectives.json": ("uniqueItems", "$.learning_objectives"),
    "course-input.extra-field.json": ("additionalProperties", "$"),
    "course-input.missing-region.json": ("required", "$"),
    "course-input.too-many-objectives.json": ("maxItems", "$.learning_objectives"),
    "course-input.unsupported-language.json": ("enum", "$.language"),
    "course-plan.formats-missing-video.json": ("contains", "$.formats"),
    "course-plan.no-video.json": ("const", "$.media_plan.videos_per_lesson"),
    "course-plan.video-too-long.json": ("maximum", "$.media_plan.target_video_minutes"),
    "course.bad-objective-id.json": ("pattern", "$.frame.objectives[0].id"),
    "course.in-review-without-content.json": ("required", "$"),
    "export-manifest.traversal-path.json": ("pattern", "$.files[0].path"),
    "game-pack.empty-maps.json": ("minItems", "$.real_map_and_location_names.maps"),
    "game-pack.named-expert-role-as-name.json": ("not", "$.knowledge_base[0].source.name"),
    "game-pack.named-expert-without-name.json": ("required", "$.knowledge_base[0].source"),
    "game-pack.non-http-source-url.json": ("pattern", "$.knowledge_base[0].source.url"),
    "game-pack.official-url-missing-url.json": ("required", "$.knowledge_base[0].source"),
    "game-pack.reference-url-game-fact.json": ("const", "$.knowledge_base[0].category"),
    "game-pack.unverified-patch-with-version.json": ("const", "$.patch_version"),
    "game-pack.unverified-with-date.json": ("not", "$.knowledge_base[0].verified_at"),
    "game-pack.verified-maps-without-source.json": ("required", "$.real_map_and_location_names.maps_provenance"),
    "game-pack.verified-patch-without-source.json": ("required", "$"),
    "game-pack.verified-without-source.json": ("required", "$.knowledge_base[0]"),
    "lesson.verified-without-source.json": ("required", "$.claims[0].verification"),
    "qa-report.approved-without-reviewer.json": ("required", "$.review"),
    "qa-report.reviewer-not-a-user.json": ("pattern", "$.review.reviewer_id"),
    "storyboard-scene.point-off-canvas.json": ("maximum", "$.visual.markers[0].at[0]"),
}


def test_every_invalid_example_has_an_expected_failure() -> None:
    names = {p.name for p in _examples("invalid")}
    assert names == set(EXPECTED_FAILURES), f"mismatch: {names ^ set(EXPECTED_FAILURES)}"


@pytest.mark.parametrize("path", _examples("invalid"), ids=lambda p: p.name)
def test_invalid_examples_fail_for_the_stated_reason(path: Path) -> None:
    errors = list(_validator(_schema_name(path)).iter_errors(_load(path)))
    found = {(e.validator, e.json_path) for e in errors}
    assert found == {EXPECTED_FAILURES[path.name]}, f"{path.name}: {sorted(found)}"


def test_openapi_document_is_valid() -> None:
    spec, base_uri = read_from_filename(str(ROOT / "openapi.yaml"))
    validate(spec, base_uri=base_uri)


def _refs(node: object) -> list[str]:
    if isinstance(node, dict):
        found = [node["$ref"]] if isinstance(node.get("$ref"), str) else []
        return found + [r for v in node.values() for r in _refs(v)]
    if isinstance(node, list):
        return [r for v in node for r in _refs(v)]
    return []


def _resolve(base: Path, ref: str) -> None:
    """Resolve a $ref (relative file and/or JSON pointer) against the file it appears in."""
    file_part, _, pointer = ref.partition("#")
    target = (base.parent / file_part).resolve() if file_part else base
    assert target.is_file(), f"{base.name}: {ref} -> missing file {target}"
    text = target.read_text(encoding="utf-8")
    node = yaml.safe_load(text) if target.suffix in {".yaml", ".yml"} else json.loads(text)
    for token in [t for t in pointer.split("/") if t]:
        token = token.replace("~1", "/").replace("~0", "~")
        assert isinstance(node, dict) and token in node, f"{base.name}: {ref} -> no '{token}'"
        node = node[token]


@pytest.mark.parametrize(
    "path",
    [ROOT / "openapi.yaml", *sorted(SCHEMAS.glob("*.schema.json"))],
    ids=lambda p: p.name,
)
def test_every_ref_resolves(path: Path) -> None:
    """openapi-spec-validator does not resolve every $ref (e.g. inside request bodies)."""
    text = path.read_text(encoding="utf-8")
    doc = yaml.safe_load(text) if path.suffix == ".yaml" else json.loads(text)
    for ref in _refs(doc):
        _resolve(path, ref)


def test_openapi_uses_every_document_schema() -> None:
    text = (ROOT / "openapi.yaml").read_text(encoding="utf-8")
    for name in REQUIRED_SCHEMAS - {"common"}:
        assert f"./schemas/{name}.schema.json" in text, f"openapi.yaml never references {name}"


def test_every_api_operation_declares_roles() -> None:
    """PRD §12: role checks on every API call. Every /api operation lists its roles."""
    spec = yaml.safe_load((ROOT / "openapi.yaml").read_text(encoding="utf-8"))
    allowed = {"admin", "designer", "reviewer", "viewer"}
    for path, item in spec["paths"].items():
        for method, op in item.items():
            if method not in {"get", "post", "put", "patch", "delete"}:
                continue
            if not path.startswith("/api/"):
                continue
            if op.get("x-onebe-public") is True:
                # Only sign-in may be public, and it must say so twice: no auth, no roles.
                assert path.startswith("/api/v1/auth/"), f"{method.upper()} {path} is public"
                assert op.get("security") == [], f"{method.upper()} {path}: public needs security: []"
                assert "x-onebe-roles" not in op, f"{method.upper()} {path} is public and has roles"
                continue
            roles = op.get("x-onebe-roles")
            assert roles, f"{method.upper()} {path} has no x-onebe-roles"
            assert set(roles) <= allowed, f"{method.upper()} {path} has unknown roles {roles}"
            content_path = path.startswith(("/api/v1/courses", "/api/v1/runs", "/api/v1/exports"))
            if method != "get" and content_path:
                # PRD §3: Admin manages users, packs, models and costs. It never writes course
                # content or review decisions on its own role.
                assert "admin" not in roles, f"{method.upper()} {path} grants a write to admin"
                assert "viewer" not in roles, f"{method.upper()} {path} lets viewer write"


def _component_validator(name: str) -> Draft202012Validator:
    spec = yaml.safe_load((ROOT / "openapi.yaml").read_text(encoding="utf-8"))
    schema = spec["components"]["schemas"][name]
    return Draft202012Validator(schema, registry=REGISTRY, format_checker=FormatChecker())


def _as_claim_edits(claims: list[dict]) -> list[dict]:
    """What a client sends: claim text plus proposed sources, never a verification status."""
    edits = []
    for claim in claims:
        edit = {"text": claim["text"]}
        if claim["verification"].get("source_ids"):
            edit["source_ids"] = claim["verification"]["source_ids"]
        edits.append(edit)
    return edits


def _edit_from(doc: dict, server_owned: list[str]) -> dict:
    edit = {k: v for k, v in doc.items() if k not in server_owned}
    if "claims" in edit:
        edit["claims"] = _as_claim_edits(edit["claims"])
    return edit


ITEM_SERVER_OWNED = ["id", "course_id", "meta"]
ITEM_EXAMPLES = sorted(p.name for p in (EXAMPLES / "valid").glob("assessment-item.*.json"))


@pytest.mark.parametrize(
    ("component", "source_example", "server_owned"),
    [
        ("CourseEdit", "course.json", ["id", "input", "status", "game_patch_version", "meta"]),
        ("LessonEdit", "lesson.json", ["id", "course_id", "module_id", "game_patch_version", "meta"]),
        ("SceneEdit", "storyboard-scene.tactical-map.json", ["id", "lesson_id", "order", "template_version", "meta"]),
        *[("AssessmentItemEdit", name, ITEM_SERVER_OWNED) for name in ITEM_EXAMPLES],
    ],
)
def test_edit_requests_reject_server_owned_fields(
    component: str, source_example: str, server_owned: list[str]
) -> None:
    """A designer must not be able to set status (e.g. 'approved') or ids through an edit (PRD §8)."""
    validator = _component_validator(component)
    doc = _load(EXAMPLES / "valid" / source_example)
    edit = _edit_from(doc, server_owned) | {"base_version": 1}
    errors = list(validator.iter_errors(edit))
    assert not errors, [e.message for e in errors]
    for field in server_owned:
        assert not validator.is_valid(edit | {field: doc[field]}), f"{component} accepts {field}"
    without_version = {k: v for k, v in edit.items() if k != "base_version"}
    assert not validator.is_valid(without_version), f"{component} accepts an edit without base_version"
    if component == "CourseEdit":
        assert not validator.is_valid(edit | {"status": "approved"})


@pytest.mark.parametrize("source_example", ITEM_EXAMPLES)
def test_hand_made_assessment_item_needs_no_server_fields(source_example: str) -> None:
    """R1: a create request carries no id, course_id, meta or run id; the server assigns them."""
    validator = _component_validator("AssessmentItemCreate")
    doc = _load(EXAMPLES / "valid" / source_example)
    create = _edit_from(doc, ITEM_SERVER_OWNED)
    errors = list(validator.iter_errors(create))
    assert not errors, [e.message for e in errors]
    for field in ITEM_SERVER_OWNED:
        assert not validator.is_valid(create | {field: doc[field]}), f"create accepts {field}"
    assert not validator.is_valid(create | {"surprise": 1})


def test_assessment_item_create_keeps_type_rules() -> None:
    validator = _component_validator("AssessmentItemCreate")
    mcq = _edit_from(_load(EXAMPLES / "valid" / "assessment-item.mcq.json"), ITEM_SERVER_OWNED)
    assert not validator.is_valid(mcq | {"rubric": {"levels": [], "criteria": []}})
    no_correct = mcq | {"options": [o | {"correct": False} for o in mcq["options"]]}
    assert not validator.is_valid(no_correct)


@pytest.mark.parametrize(
    ("component", "source_example", "server_owned"),
    [
        ("LessonEdit", "lesson.json", ["id", "course_id", "module_id", "game_patch_version", "meta"]),
        ("AssessmentItemEdit", "assessment-item.mcq.json", ITEM_SERVER_OWNED),
        ("AssessmentItemCreate", "assessment-item.mcq.json", ITEM_SERVER_OWNED),
    ],
)
def test_clients_cannot_set_claim_verification(
    component: str, source_example: str, server_owned: list[str]
) -> None:
    """R2: verification is computed by the server against the knowledge base (PRD §8)."""
    validator = _component_validator(component)
    edit = _edit_from(_load(EXAMPLES / "valid" / source_example), server_owned) | {"base_version": 1}
    if component == "AssessmentItemCreate":
        del edit["base_version"]
    forged = {"text": "Made-up fact.", "verification": {"status": "verified", "source_ids": ["kb_made_up"]}}
    assert not validator.is_valid(edit | {"claims": [forged]})
    proposal = {"text": "A claim with a proposed source.", "source_ids": ["kb_made_up"]}
    assert validator.is_valid(edit | {"claims": [proposal]})


def _unconstrained_strings(node: object, path: str = "$") -> list[str]:
    found: list[str] = []
    if isinstance(node, dict):
        node_type = node.get("type")
        is_string = node_type == "string" or (isinstance(node_type, list) and "string" in node_type)
        if is_string and not {"pattern", "enum", "const", "format", "$ref"} & node.keys():
            found.append(path)
        for key, value in node.items():
            found += _unconstrained_strings(value, f"{path}/{key}")
    elif isinstance(node, list):
        for index, value in enumerate(node):
            found += _unconstrained_strings(value, f"{path}/{index}")
    return found


@pytest.mark.parametrize("schema_path", sorted(SCHEMAS.glob("*.schema.json")), ids=lambda p: p.name)
def test_every_string_rejects_blank_text(schema_path: Path) -> None:
    """R3: optional text may be omitted, but when present it must not be blank."""
    assert not _unconstrained_strings(_load(schema_path))


# A validation error about the whole body has an empty path, so this one string may be blank.
OPENAPI_BLANK_ALLOWED = {"$/components/schemas/Problem/properties/errors/items/properties/path"}


def test_every_openapi_string_rejects_blank_text() -> None:
    spec = yaml.safe_load((ROOT / "openapi.yaml").read_text(encoding="utf-8"))
    assert set(_unconstrained_strings(spec)) == OPENAPI_BLANK_ALLOWED


def test_assessment_item_closed_objects_list_every_body_field() -> None:
    """The stored item and both requests close the object with additionalProperties, so each must
    list every itemBody field (as `true`). A field added to itemBody but not listed would be rejected."""
    item = _load(SCHEMAS / "assessment-item.schema.json")
    body = set(item["$defs"]["itemBody"]["properties"])
    spec = yaml.safe_load((ROOT / "openapi.yaml").read_text(encoding="utf-8"))["components"]["schemas"]
    expected = {
        "stored item": (set(item["properties"]), body | {"id", "course_id", "meta", "claims"}),
        "AssessmentItemCreate": (set(spec["AssessmentItemCreate"]["properties"]), body | {"claims"}),
        "AssessmentItemEdit": (set(spec["AssessmentItemEdit"]["properties"]), body | {"claims", "base_version"}),
    }
    for name, (listed, wanted) in expected.items():
        assert listed == wanted, f"{name}: {listed ^ wanted}"


def test_phase4_review_and_version_schemas() -> None:
    """Phase 4 additions validate rejected status, review metadata, and version diff contracts."""
    course = _load(EXAMPLES / "valid" / "course.json") | {"status": "rejected"}
    assert list(_validator("course").iter_errors(course)) == []

    qa = _load(EXAMPLES / "valid" / "qa-report.json")
    qa["review"] = {
        "status": "approved",
        "reviewer_id": "usr_01JF3Q8Z9X4K2M7N5P6R8S0T1V",
        "decided_at": "2026-12-11T12:00:00Z",
        "comment": "Checked claims against patch 4.7.0.",
        "round": 2,
        "self_approval": False,
        "lesson_comments": [
            {
                "lesson_id": "les_01JF3Q8Z9X4K2M7N5P6R8S0T3B",
                "comment": "Zone timing example verified.",
            }
        ],
    }
    assert list(_validator("qa-report").iter_errors(qa)) == []

    summary_validator = _component_validator("CourseVersionSummary")
    assert list(
        summary_validator.iter_errors(
            {
                "version": 3,
                "reason": "lesson_edit",
                "actor_id": "usr_01JF3Q8Z9X4K2M7N5P6R8S0T1V",
                "actor_name": "Design Lead",
                "status": "in_review",
                "lesson_count": 4,
                "assessment_count": 5,
                "created_at": "2026-12-11T12:00:00Z",
            }
        )
    ) == []

    diff_validator = _component_validator("CourseVersionDiff")
    assert list(
        diff_validator.iter_errors(
            {
                "course_id": "crs_01JF3Q8Z9X4K2M7N5P6R8S0T1V",
                "from_version": 2,
                "to_version": 3,
                "summary": "1 frame field, 1 lesson modified",
                "frame_changes": [{"field": "title", "before": "Old", "after": "New"}],
                "module_changes": [],
                "lesson_changes": [
                    {
                        "lesson_id": "les_01JF3Q8Z9X4K2M7N5P6R8S0T3B",
                        "title": "Early Rotations",
                        "change": "modified",
                        "changed_fields": ["explanation"],
                    }
                ],
                "assessment_changes": [],
            }
        )
    ) == []


def test_repo_game_packs_validate() -> None:
    """Every JSON file in repo-root game_packs/ validates against game-pack.schema.json (E04-S02)."""
    packs_dir = ROOT.parent / "game_packs"
    files = sorted(packs_dir.glob("*.json"))
    ids = set()
    validator = _validator("game-pack")
    for path in files:
        doc = _load(path)
        errors = sorted(validator.iter_errors(doc), key=str)
        assert not errors, f"{path.name}: " + "\n".join(f"{list(e.absolute_path)}: {e.message}" for e in errors)
        assert doc["id"] == path.stem, f"{path.name}: id {doc['id']!r} != filename stem {path.stem!r}"
        names = doc["real_map_and_location_names"]
        listed = {n.lower() for n in (*names["maps"], *names["locations"])}
        stray = {t for t in names.get("generic_terms", []) if t.lower() not in listed}
        assert not stray, f"{path.name}: generic_terms not in maps or locations: {sorted(stray)}"
        ids.add(doc["id"])
    assert {"bgmi", "free-fire", "valorant"} <= ids


def test_repo_game_packs_keep_publisher_facts_and_onebe_policy_apart() -> None:
    """Verified facts cite a publisher or a named expert; GG Life pages back only scope entries;
    ONEBE guardrails live in onebe_policy_notes, never in a verified fact (PR #41 review)."""
    for path in sorted((ROOT.parent / "game_packs").glob("*.json")):
        doc = _load(path)
        for entry in doc["knowledge_base"]:
            if entry["status"] != "verified":
                continue
            kinds = {s["kind"] for s in [entry["source"], *entry.get("additional_sources", [])]}
            if entry["category"] == "scope":
                assert kinds == {"reference_url"}, f"{path.name} {entry['id']}: scope entries cite the page they describe"
            else:
                assert "reference_url" not in kinds, f"{path.name} {entry['id']}: game facts need a publisher source"
            assert "ONEBE" not in entry["fact"], f"{path.name} {entry['id']}: ONEBE policy belongs in onebe_policy_notes"
        if doc["patch_status"] == "verified":
            assert doc["patch_source"]["kind"] == "official_url"
