"""Tests for Game Packs schema, registry, and endpoints (E04-S01 to E04-S03)."""

from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from onebe_api.config import AuthMode, Environment, Settings
from onebe_api.game_packs import GamePackError, GamePackRegistry
from onebe_api.main import create_app
from onebe_api.schemas import validate_document

from .conftest import sign_in
from .test_contract import _validator


def _minimal_pack(pack_id: str, *, enabled: bool = True) -> dict[str, Any]:
    return {
        "id": pack_id,
        "name": pack_id.replace("-", " ").title(),
        "edition": f"{pack_id.title()} Standard Edition",
        "publisher": "Example Games, Inc.",
        "trademark_notice": (
            f"{pack_id.title()} is a trademark of Example Games, Inc. "
            "This course is independent and is not affiliated with Example Games."
        ),
        "patch_version": "unverified",
        "patch_status": "unverified",
        "patch_checked_at": "2026-12-11",
        "enabled": enabled,
        "regions": ["India"],
        "modes": ["3v3 Competitive"],
        "defaults": {
            "module_count": 3,
            "lessons_per_module": 2,
            "target_video_minutes": 3.0,
        },
        "knowledge_base": [
            {
                "id": f"{pack_id}.rules.core",
                "category": "rules",
                "title": "Core match rules",
                "fact": (
                    "Two teams of three players compete to score goals across a five-minute match."
                ),
                "tags": ["rules", "3v3", "scoring"],
                "status": "verified",
                "source": {
                    "kind": "named_expert",
                    "label": "Coach sign-off",
                    "name": "Example Coach",
                    "role": "GG Life Head Coach",
                },
                "verified_at": "2026-12-11",
            }
        ],
        "pronunciation_lexicon": [
            {"term": "Boost", "ipa": "bu\u02d0st"},
        ],
        "real_map_and_location_names": {
            "maps": ["DFH Stadium"],
            "maps_provenance": {
                "status": "unverified",
                "checked_at": "2026-12-11",
                "note": "Test list.",
            },
            "locations": ["Mid Boost"],
            "locations_provenance": {
                "status": "unverified",
                "checked_at": "2026-12-11",
                "note": "Test list.",
            },
        },
    }


@pytest.mark.parametrize("role", ["admin", "designer", "reviewer", "viewer"])
def test_builtin_game_packs_load_validate_and_match_contract(client: TestClient, role: str) -> None:
    sign_in(client, role)
    resp = client.get("/api/v1/game-packs")
    assert resp.status_code == 200
    summaries = resp.json()
    assert {item["id"] for item in summaries} == {"bgmi", "free-fire", "valorant"}
    for summary in summaries:
        _validator("GamePackSummary").validate(summary)
        detail = client.get(f"/api/v1/game-packs/{summary['id']}")
        assert detail.status_code == 200
        doc = detail.json()
        validate_document("game-pack", doc)
        statuses = {entry["status"] for entry in doc["knowledge_base"]}
        assert statuses == {"verified", "unverified"}
        assert doc["pronunciation_lexicon"]
        assert doc["real_map_and_location_names"]["maps"]
        assert doc["real_map_and_location_names"]["locations"]


def test_game_packs_require_authentication(client: TestClient) -> None:
    assert client.get("/api/v1/game-packs").status_code == 401
    assert client.get("/api/v1/game-packs/bgmi").status_code == 401


def test_trademark_notices_follow_game_ip_policy(client: TestClient) -> None:
    sign_in(client, "viewer")
    bgmi = client.get("/api/v1/game-packs/bgmi").json()
    ff = client.get("/api/v1/game-packs/free-fire").json()
    val = client.get("/api/v1/game-packs/valorant").json()

    assert "KRAFTON" in bgmi["trademark_notice"]
    assert "Garena Online Private Limited" in ff["trademark_notice"]
    assert "Riot Games" in val["trademark_notice"]
    # GAME_IP_POLICY guardrail 2: never reuse Riot's Legal Jibber Jabber fan-asset notice.
    assert "jibber jabber" not in val["trademark_notice"].lower()


def test_adding_new_game_pack_requires_no_code_change(tmp_path: Path) -> None:
    """E04-S01: dropping a new valid game-pack JSON makes it available with zero code changes."""
    pack_doc = _minimal_pack("rocket-league", enabled=True)
    disabled_doc = _minimal_pack("archived-game", enabled=False)
    (tmp_path / "rocket-league.json").write_text(json.dumps(pack_doc), encoding="utf-8")
    (tmp_path / "archived-game.json").write_text(json.dumps(disabled_doc), encoding="utf-8")

    settings = Settings(
        env=Environment.TEST,
        auth_mode=AuthMode.DEV,
        game_packs_dir=str(tmp_path),
        _env_file=None,
    )
    with TestClient(create_app(settings)) as client:
        sign_in(client, "designer")
        listed = client.get("/api/v1/game-packs")
        assert listed.status_code == 200
        assert [item["id"] for item in listed.json()] == ["rocket-league"]

        detail = client.get("/api/v1/game-packs/rocket-league")
        assert detail.status_code == 200
        validate_document("game-pack", detail.json())

        # Disabled packs are hidden from non-admins.
        assert client.get("/api/v1/game-packs/archived-game").status_code == 404
        assert client.get("/api/v1/game-packs/nonexistent").status_code == 404

        # Admins can inspect disabled packs directly.
        sign_in(client, "admin")
        admin_detail = client.get("/api/v1/game-packs/archived-game")
        assert admin_detail.status_code == 200
        assert admin_detail.json()["enabled"] is False


def test_registry_rejects_invalid_pack_files(tmp_path: Path) -> None:
    # Verified entry without source fails schema validation on load.
    bad = _minimal_pack("bad-game")
    del bad["knowledge_base"][0]["source"]
    (tmp_path / "bad-game.json").write_text(json.dumps(bad), encoding="utf-8")
    with pytest.raises(GamePackError, match=r"bad-game\.json"):
        GamePackRegistry.from_dir(tmp_path)

    # Filename/id mismatch fails fast.
    (tmp_path / "bad-game.json").unlink()
    good = _minimal_pack("other-id")
    (tmp_path / "wrong-name.json").write_text(json.dumps(good), encoding="utf-8")
    with pytest.raises(GamePackError, match="must match filename stem"):
        GamePackRegistry.from_dir(tmp_path)

    # Duplicate knowledge_base entry id fails fast.
    (tmp_path / "wrong-name.json").unlink()
    dup_kb = _minimal_pack("dup-kb")
    dup_kb["knowledge_base"].append(dict(dup_kb["knowledge_base"][0]))
    (tmp_path / "dup-kb.json").write_text(json.dumps(dup_kb), encoding="utf-8")
    with pytest.raises(GamePackError, match="duplicate knowledge_base id"):
        GamePackRegistry.from_dir(tmp_path)

    # Duplicate pronunciation_lexicon term (case-insensitive) fails fast.
    (tmp_path / "dup-kb.json").unlink()
    dup_lex = _minimal_pack("dup-lex")
    dup_lex["pronunciation_lexicon"].append({"term": "boost", "ipa": "bu\u02d0st"})
    (tmp_path / "dup-lex.json").write_text(json.dumps(dup_lex), encoding="utf-8")
    with pytest.raises(GamePackError, match="duplicate pronunciation_lexicon term"):
        GamePackRegistry.from_dir(tmp_path)

    # Malformed JSON fails fast.
    (tmp_path / "dup-lex.json").unlink()
    (tmp_path / "broken.json").write_text("{not valid json", encoding="utf-8")
    with pytest.raises(GamePackError, match="failed to read JSON"):
        GamePackRegistry.from_dir(tmp_path)

    # Missing explicit directory fails fast rather than returning an empty registry.
    with pytest.raises(GamePackError, match="not found"):
        GamePackRegistry.from_dir(tmp_path / "does-not-exist")


def test_registry_documents_are_isolated_copies() -> None:
    """Callers get a fresh copy: mutating one document never changes the cached pack."""
    registry = GamePackRegistry.from_dir()
    bgmi = registry.get("bgmi")
    assert bgmi is not None
    first = bgmi.to_document()
    first["modes"].append("mutated")
    first["knowledge_base"][0]["fact"] = "mutated"
    second = bgmi.to_document()
    assert "mutated" not in second["modes"]
    assert second["knowledge_base"][0]["fact"] != "mutated"
    assert first is not second


def test_packs_record_a_sourced_patch_version() -> None:
    """E04-S02 / PRD §8: each pack records a real patch with its official source and check date."""
    registry = GamePackRegistry.from_dir()
    # Structural, so a pack refresh needs no test edit: a verified patch has a real version,
    # an official https source and a valid check date.
    for pack_id in ("bgmi", "free-fire", "valorant"):
        pack = registry.get(pack_id)
        assert pack is not None
        assert pack.patch_status == "verified"
        assert pack.patch_version not in ("", "unverified")
        assert re.fullmatch(r"\d+(\.\d+)+", pack.patch_version), pack.patch_version
        assert pack.patch_source_url is not None
        assert pack.patch_source_url.startswith("https://")
        date.fromisoformat(pack.patch_checked_at)


def test_free_fire_pack_targets_free_fire_india() -> None:
    registry = GamePackRegistry.from_dir()
    ff = registry.get("free-fire")
    assert ff is not None
    assert ff.edition == "Free Fire India"
    assert ff.regions == ("India",)
    assert "Free Fire India" in ff.trademark_notice


def test_kb_matcher_ignores_scope_and_policy_and_needs_two_words() -> None:
    registry = GamePackRegistry.from_dir()
    bgmi = registry.get("bgmi")
    assert bgmi is not None
    # Claims may cite only verified game-fact entries.
    assert "bgmi.meta.v470_consumables" in bgmi.verified_source_ids()
    assert "bgmi.scope.gglife_pathway" not in bgmi.verified_source_ids()
    assert "bgmi.ip_policy.content_guideline" not in bgmi.verified_source_ids()
    assert "bgmi.meta.live_weapon_stats" not in bgmi.verified_source_ids()

    # GG Life page descriptions never back a claim, even on an exact wording match.
    scope_words = "fundamentals rotations engagements end-game basics"
    assert all(
        e.category not in {"scope", "ip_policy"}
        for e in registry.find_matching_kb_entries("bgmi", scope_words)
    )
    assert registry.find_matching_kb_entries("bgmi", scope_words, verified_only=True) == []
    # Publisher legal terms are not game facts either.
    assert registry.find_matching_kb_entries("bgmi", "paid access license KRAFTON IP") == []

    # One shared word is not enough; stopwords do not count.
    assert registry.find_matching_kb_entries("bgmi", "bandage", verified_only=True) == []
    assert registry.find_matching_kb_entries("bgmi", "the and for with", verified_only=True) == []

    matches = registry.find_matching_kb_entries(
        "bgmi", "Bandage heal amount and Med Kit use time", verified_only=True
    )
    assert [m.id for m in matches][:1] == ["bgmi.meta.v470_consumables"]
    assert matches[0].source_urls == ("https://www.battlegroundsmobileindia.com/en/news/11408",)

    with pytest.raises(ValueError, match="min_overlap"):
        registry.find_matching_kb_entries("bgmi", "bandage", min_overlap=0)


def test_map_reference_matching_is_phrase_aware() -> None:
    """Guardrail 3 helper: whole-word phrases; generic words count only beside a real name."""
    registry = GamePackRegistry.from_dir()
    bgmi = registry.get("bgmi")
    val = registry.get("valorant")
    assert bgmi is not None
    assert val is not None
    assert "erangel" in bgmi.forbidden_map_terms()
    assert "pochinki" in bgmi.forbidden_map_terms()

    # Generic words alone (a fictional layout) are not flagged.
    assert bgmi.find_real_map_references(["School", "Ruins", "Power Plant"]) == []
    assert val.find_real_map_references(["A Main", "B Main", "C Long", "Split push"]) == []
    # Substrings are not words.
    assert val.find_real_map_references(["Binding angles", "a maintenance route"]) == []
    # Distinctive names are flagged anywhere, case-insensitively, across whitespace.
    assert val.find_real_map_references(["Rotate to b   hookah"]) == ["B Hookah"]
    assert bgmi.find_real_map_references(["Drop at POCHINKI"]) == ["Pochinki"]
    # With a distinctive name present, generic names in the same diagram count too.
    assert bgmi.find_real_map_references(["Erangel", "School", "Mylta Power"]) == [
        "Erangel",
        "Mylta Power",
        "School",
    ]


def test_registry_rejects_generic_terms_not_in_lists(tmp_path: Path) -> None:
    bad = _minimal_pack("generic-game")
    bad["real_map_and_location_names"]["generic_terms"] = ["Not Listed"]
    (tmp_path / "generic-game.json").write_text(json.dumps(bad), encoding="utf-8")
    with pytest.raises(GamePackError, match="generic_terms not listed"):
        GamePackRegistry.from_dir(tmp_path)


def test_named_expert_needs_a_name_and_gg_life_role(tmp_path: Path) -> None:
    """E04-S03: a named expert source carries a person's name and their GG Life role."""
    for source in (
        {"kind": "named_expert", "label": "Coach sign-off", "role": "GG Life Head Coach"},
        {
            "kind": "named_expert",
            "label": "Coach sign-off",
            "name": "GG Life Head Coach",
            "role": "GG Life Head Coach",
        },
        {"kind": "named_expert", "label": "Coach sign-off", "name": "Asha Rao", "role": "Coach"},
    ):
        bad = _minimal_pack("expert-game")
        bad["knowledge_base"][0]["source"] = source
        (tmp_path / "expert-game.json").write_text(json.dumps(bad), encoding="utf-8")
        with pytest.raises(GamePackError, match=r"expert-game\.json"):
            GamePackRegistry.from_dir(tmp_path)


def _client_for(tmp_path: Path, *packs: dict[str, Any]) -> TestClient:
    for doc in packs:
        (tmp_path / f"{doc['id']}.json").write_text(json.dumps(doc), encoding="utf-8")
    settings = Settings(
        env=Environment.TEST,
        auth_mode=AuthMode.DEV,
        game_packs_dir=str(tmp_path),
        _env_file=None,
    )
    return TestClient(create_app(settings))


def test_admins_can_list_disabled_packs(tmp_path: Path) -> None:
    """listGamePacks: enabled packs by default; include_disabled=true is Admin-only (S17)."""
    packs = (_minimal_pack("live-game"), _minimal_pack("archived-game", enabled=False))
    with _client_for(tmp_path, *packs) as client:
        sign_in(client, "admin")
        default = client.get("/api/v1/game-packs").json()
        assert [p["id"] for p in default] == ["live-game"]
        everything = client.get("/api/v1/game-packs", params={"include_disabled": "true"})
        assert everything.status_code == 200
        body = everything.json()
        assert [(p["id"], p["enabled"]) for p in body] == [
            ("archived-game", False),
            ("live-game", True),
        ]
        for item in body:
            _validator("GamePackSummary").validate(item)

        for role in ("designer", "reviewer", "viewer"):
            sign_in(client, role)
            denied = client.get("/api/v1/game-packs", params={"include_disabled": "true"})
            assert denied.status_code == 403
            assert denied.headers["content-type"].startswith("application/problem+json")
            _validator("Problem").validate(denied.json())
            assert client.get("/api/v1/game-packs").status_code == 200


def test_malformed_pack_id_is_a_validation_error(client: TestClient) -> None:
    """The path follows the contract's gamePackId pattern: malformed ids get 400 problem+json."""
    sign_in(client, "viewer")
    for bad in ("BGMI", "bgmi_", "-bgmi", "free--fire", "a" * 41):
        resp = client.get(f"/api/v1/game-packs/{bad}")
        assert resp.status_code == 400, bad
        assert resp.headers["content-type"].startswith("application/problem+json")
        _validator("Problem").validate(resp.json())
    # Well-formed but unknown ids stay 404.
    assert client.get("/api/v1/game-packs/unknown-game").status_code == 404
    # Malformed ids still need a session first.
    client.cookies.clear()
    assert client.get("/api/v1/game-packs/BGMI").status_code == 401
