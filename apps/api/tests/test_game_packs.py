"""Tests for Game Packs schema, registry, and endpoints (E04-S01 to E04-S03)."""

from __future__ import annotations

import json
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
        "patch_version": "2026-Q4-test",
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
                    "label": "GG Life Head Coach",
                },
                "verified_at": "2026-12-11",
            }
        ],
        "pronunciation_lexicon": [
            {"term": "Boost", "ipa": "bu\u02d0st"},
        ],
        "real_map_and_location_names": {
            "maps": ["DFH Stadium"],
            "locations": ["Mid Boost"],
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


def test_registry_lookup_helpers_and_response_isolation(client: TestClient) -> None:
    registry = GamePackRegistry.from_dir()
    bgmi = registry.get("bgmi")
    assert bgmi is not None
    assert "erangel" in bgmi.forbidden_map_terms()
    assert "pochinki" in bgmi.forbidden_map_terms()
    assert "bgmi.pathway.scope" in bgmi.verified_source_ids()
    assert "bgmi.meta.live_weapon_stats" not in bgmi.verified_source_ids()

    matches = registry.find_matching_kb_entries(
        "bgmi", "rotations engagements end-game", verified_only=True
    )
    assert matches
    assert matches[0].id == "bgmi.pathway.scope"

    # Mutating a fetched payload must not corrupt cached registry state.
    sign_in(client, "viewer")
    first = client.get("/api/v1/game-packs/bgmi").json()
    first["modes"].append("mutated")
    second = client.get("/api/v1/game-packs/bgmi").json()
    assert "mutated" not in second["modes"]
