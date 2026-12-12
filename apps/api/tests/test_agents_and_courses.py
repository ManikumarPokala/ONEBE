"""End-to-end tests for Phase 3 runtime agents, claim verification, and Courses/Runs API."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any, cast

import pytest
import yaml
from fastapi import FastAPI
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT202012
from sqlalchemy import select

from onebe_api.agents import build_phase3_registry, build_phase3_schemas, verify_claims
from onebe_api.config import AuthMode, Environment, Settings
from onebe_api.engine import StepStatus
from onebe_api.game_packs import GamePackRegistry
from onebe_api.main import create_app
from onebe_api.models import AuditLogRow, CourseVersionRow, RunStepRow
from onebe_api.schemas import validate_document

from .conftest import sign_in

CONTRACTS = Path(__file__).resolve().parents[3] / "contracts"


def _app(client: TestClient) -> FastAPI:
    return cast(FastAPI, client.app)


def _openapi_validator(component: str) -> Draft202012Validator:
    spec = yaml.safe_load((CONTRACTS / "openapi.yaml").read_text(encoding="utf-8"))
    resources = []
    for path in (CONTRACTS / "schemas").glob("*.schema.json"):
        resource = Resource.from_contents(
            yaml.safe_load(path.read_text(encoding="utf-8")), default_specification=DRAFT202012
        )
        resources += [
            (n, resource) for n in (path.name, f"schemas/{path.name}", f"./schemas/{path.name}")
        ]
    resources.append(("openapi", Resource.from_contents(spec, default_specification=DRAFT202012)))
    return Draft202012Validator(
        {"$ref": f"openapi#/components/schemas/{component}"},
        registry=Registry().with_resources(resources),
        format_checker=FormatChecker(),
    )


def _wait_run(client: TestClient, run_id: str, *, timeout: float = 30.0) -> dict[str, Any]:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        res = client.get(f"/api/v1/runs/{run_id}")
        assert res.status_code == 200, res.text
        data = res.json()
        assert isinstance(data, dict)
        _openapi_validator("Run").validate(data)
        if data["status"] in {"succeeded", "failed", "cancelled"}:
            return data
        time.sleep(0.02)
    raise AssertionError(f"Run {run_id} did not settle within {timeout}s")


def _sample_input(game: str, topic: str) -> dict[str, Any]:
    return {
        "game": game,
        "topic": topic,
        "target_audience": "Competitive mobile & PC ranked players aiming for scrim readiness",
        "skill_level": "intermediate",
        "region": "India",
        "language": "en",
        "learning_objectives": [
            "Analyze early-game drop or round macro priorities cleanly",
            "Execute coordinated utility and communication protocols under pressure",
            "Review post-match mistakes and build repeatable corrective drills",
        ],
    }


def test_single_model_client_shared_across_llm_agents(client: TestClient) -> None:
    """E06-S03 / E09-S03: every LLM-backed agent uses the exact same ModelClient instance."""
    app = _app(client)
    model = app.state.model_client
    registry = app.state.workflow_engine.registry
    for role_name in (
        "instructional_design",
        "curriculum",
        "content",
        "assessment",
        "refinement",
        "refinement:lesson",
        "refinement:assessment_item",
        "refinement:course",
    ):
        agent = registry.get(role_name)
        assert agent._model is model


def test_verify_claims_rejects_fabricated_verification_and_sources() -> None:
    """E07-S04: server verification ignores LLM verification flags and checks KB match."""
    app = create_app(
        Settings(env=Environment.TEST, auth_mode=AuthMode.DEV, database_url=None, _env_file=None)
    )
    packs: GamePackRegistry = app.state.game_packs
    bgmi = packs.get("bgmi")
    assert bgmi is not None
    # One verified claim backed by BGMI v4.7.0 weapon/reload facts, one unbacked claim.
    claims = verify_claims(
        [
            {
                "text": (
                    "BGMI v4.7.0 weapon adjustments resume interrupted empty-magazine "
                    "reloads and cut ACE32 reload time by 5 percent."
                ),
                "source_ids": ["kb_999", "bgmi.weapons.v470_adjustments"],
                "verification": {"status": "verified", "source_ids": ["fabricated"]},
            },
            {
                "text": (
                    "Custom three-finger claw ADS speed guarantees zero horizontal weapon "
                    "recoil in every close-range duel."
                ),
                "source_ids": ["kb_999"],
                "verification": {"status": "verified", "source_ids": ["fake-src"]},
            },
        ],
        pack=bgmi,
        registry=packs,
    )
    assert claims[0]["verification"]["status"] == "verified"
    assert "bgmi.weapons.v470_adjustments" in claims[0]["verification"]["source_ids"]
    assert "fabricated" not in claims[0]["verification"]["source_ids"]
    assert claims[1]["verification"]["status"] == "unverified"
    assert "source_ids" not in claims[1]["verification"]


@pytest.mark.parametrize(
    ("game", "expected_patch", "topic"),
    [
        ("bgmi", "4.7.0", "Erangel Zone Rotations & Utility Timing"),
        ("free-fire", "1.134.1", "Free Fire India Clash Squad Economy & Cover"),
        ("valorant", "13.11", "VALORANT Ascent Default Control & Execute Spacing"),
    ],
)
def test_end_to_end_course_generation_all_three_games(
    client: TestClient,
    game: str,
    expected_patch: str,
    topic: str,
) -> None:
    """Create course -> plan -> designer edit -> full generation -> validate every entity."""
    headers = sign_in(client, "designer")
    app = _app(client)
    schemas_dir = app.state.schemas_dir

    # 1. Create course draft from the 7 inputs
    created = client.post("/api/v1/courses", headers=headers, json=_sample_input(game, topic))
    assert created.status_code == 201, created.text
    summary = created.json()
    _openapi_validator("CourseSummary").validate(summary)
    assert summary["game"] == game
    assert summary["game_patch_version"] == expected_patch
    assert summary["status"] == "draft"
    course_id = summary["id"]

    # List endpoint + Draft course endpoint match contracts
    listed = client.get("/api/v1/courses")
    assert listed.status_code == 200
    _openapi_validator("CoursePage").validate(listed.json())
    assert any(item["id"] == course_id for item in listed.json()["items"])

    draft_course = client.get(f"/api/v1/courses/{course_id}").json()
    validate_document("course", draft_course, schemas_dir=schemas_dir)

    # Cannot launch full generation before a plan exists
    premature_full = client.post(
        f"/api/v1/courses/{course_id}/runs", headers=headers, json={"stage": "full"}
    )
    assert premature_full.status_code == 409
    _openapi_validator("Problem").validate(premature_full.json())

    # 2. Generate inferred plan
    plan_run_res = client.post(
        f"/api/v1/courses/{course_id}/runs", headers=headers, json={"stage": "plan"}
    )
    assert plan_run_res.status_code == 202, plan_run_res.text
    plan_run = _wait_run(client, plan_run_res.json()["id"])
    assert plan_run["status"] == "succeeded"
    assert all(s["attempts"] == 1 for s in plan_run["steps"])

    plan_res = client.get(f"/api/v1/courses/{course_id}/plan")
    assert plan_res.status_code == 200, plan_res.text
    plan_doc = plan_res.json()
    validate_document("course-plan", plan_doc, schemas_dir=schemas_dir)
    assert plan_doc["edited_by_designer"] is False
    assert {"text", "video", "slides", "handout"}.issubset(set(plan_doc["formats"]))

    # 3. Designer edits plan (E05-S02: change module_count & lessons_per_module)
    edited_plan = {
        **plan_doc,
        "module_count": 2,
        "lessons_per_module": 2,
        "assessment_types": ["multiple_choice", "short_answer", "assignment"],
    }
    save_plan_res = client.put(
        f"/api/v1/courses/{course_id}/plan", headers=headers, json=edited_plan
    )
    assert save_plan_res.status_code == 200, save_plan_res.text
    saved_plan = save_plan_res.json()
    validate_document("course-plan", saved_plan, schemas_dir=schemas_dir)
    assert saved_plan["edited_by_designer"] is True
    assert saved_plan["module_count"] == 2
    assert saved_plan["lessons_per_module"] == 2

    # 4. Run full generation honoring the edited plan
    full_run_res = client.post(
        f"/api/v1/courses/{course_id}/runs", headers=headers, json={"stage": "full"}
    )
    assert full_run_res.status_code == 202, full_run_res.text
    full_run = _wait_run(client, full_run_res.json()["id"])
    assert full_run["status"] == "succeeded", full_run
    assert all(s["attempts"] == 1 for s in full_run["steps"])
    telemetry = full_run["telemetry"]
    assert telemetry["tokens_in"] > 0
    assert telemetry["tokens_out"] > 0
    assert telemetry["wall_seconds"] < 1200.0
    assert telemetry["estimated_cost_usd"] >= 0.0

    # 5. Inspect generated course structure & patch version
    course_res = client.get(f"/api/v1/courses/{course_id}")
    assert course_res.status_code == 200, course_res.text
    course_doc = course_res.json()
    validate_document("course", course_doc, schemas_dir=schemas_dir)
    assert course_doc["status"] == "in_review"
    assert course_doc["game_patch_version"] == expected_patch
    assert len(course_doc["modules"]) == 2
    for module in course_doc["modules"]:
        assert len(module["lessons"]) == 2

    # 6. Inspect every generated lesson + verified/unverified claim verification (E07-S04)
    verified_claims = 0
    unverified_claims = 0
    for module in course_doc["modules"]:
        for lesson_ref in module["lessons"]:
            lesson_res = client.get(f"/api/v1/courses/{course_id}/lessons/{lesson_ref['id']}")
            assert lesson_res.status_code == 200, lesson_res.text
            lesson_doc = lesson_res.json()
            validate_document("lesson", lesson_doc, schemas_dir=schemas_dir)
            assert lesson_doc["game_patch_version"] == expected_patch
            for claim in lesson_doc["claims"]:
                if claim["verification"]["status"] == "verified":
                    verified_claims += 1
                    assert len(claim["verification"]["source_ids"]) >= 1
                else:
                    assert claim["verification"]["status"] == "unverified"
                    unverified_claims += 1
    assert verified_claims >= 1
    assert unverified_claims >= 1

    # 7. Inspect quizzes + capstone rubric assignment (E08-S01, E08-S02)
    items_res = client.get(f"/api/v1/courses/{course_id}/assessment-items")
    assert items_res.status_code == 200, items_res.text
    items = items_res.json()
    assert len(items) == 5  # 4 per-lesson quizzes + 1 capstone assignment
    item_types = set()
    for item in items:
        validate_document("assessment-item", item, schemas_dir=schemas_dir)
        item_types.add(item["type"])
    assert "multiple_choice" in item_types
    assert "short_answer" in item_types
    assert "assignment" in item_types

    # 8. Inspect QA report & unverified claims count (E10-S01)
    qa_res = client.get(f"/api/v1/courses/{course_id}/qa-report")
    assert qa_res.status_code == 200, qa_res.text
    qa_doc = qa_res.json()
    validate_document("qa-report", qa_doc, schemas_dir=schemas_dir)
    assert qa_doc["summary"]["unverified_claims"] == unverified_claims
    assert qa_doc["review"]["status"] == "pending"

    # 9. Run history & CourseVersionRow persistence
    history_res = client.get(f"/api/v1/courses/{course_id}/history")
    assert history_res.status_code == 200
    assert len(history_res.json()) == 2
    assert history_res.json()[0]["id"] == full_run["id"]

    with _app(client).state.session_factory() as db:
        versions = db.scalars(
            select(CourseVersionRow)
            .where(CourseVersionRow.course_id == course_id)
            .order_by(CourseVersionRow.version)
        ).all()
        assert [v.version for v in versions] == [1, 2, 3, 4]
        audits = db.scalars(select(AuditLogRow).where(AuditLogRow.target_id == course_id)).all()
        actions = {a.action for a in audits}
        assert {"course.created", "course.plan_updated"}.issubset(actions)


def test_rbac_csrf_and_error_paths(client: TestClient) -> None:
    """Viewers/Reviewers cannot mutate; bad cursor / unknown pack get 400; 404 on unknown IDs."""
    # Unauthenticated -> 401
    assert client.get("/api/v1/courses").status_code == 401

    designer_headers = sign_in(client, "designer")
    # Missing CSRF -> 403
    no_csrf = client.post("/api/v1/courses", json=_sample_input("bgmi", "Rotation Basics"))
    assert no_csrf.status_code == 403

    # Unknown or invalid game pack -> 400 Problem with errors[]
    bad_pack = client.post(
        "/api/v1/courses",
        headers=designer_headers,
        json=_sample_input("unknown-game", "Unknown Game Basics"),
    )
    assert bad_pack.status_code == 400
    _openapi_validator("Problem").validate(bad_pack.json())

    # Create valid course as designer
    created = client.post(
        "/api/v1/courses", headers=designer_headers, json=_sample_input("bgmi", "Drop Spots")
    )
    assert created.status_code == 201
    course_id = created.json()["id"]

    # Pagination cursor validation -> 400
    bad_cursor = client.get("/api/v1/courses", params={"cursor": "crs_nonexistent"})
    assert bad_cursor.status_code == 400
    _openapi_validator("Problem").validate(bad_cursor.json())

    # Plan not generated yet -> 404
    assert client.get(f"/api/v1/courses/{course_id}/plan").status_code == 404
    assert client.get(f"/api/v1/courses/{course_id}/qa-report").status_code == 404

    # Viewer and Reviewer can read courses but cannot create, update plan, or start runs
    for read_role in ("viewer", "reviewer"):
        ro_headers = sign_in(client, read_role)
        assert client.get("/api/v1/courses", headers=ro_headers).status_code == 200
        assert client.get(f"/api/v1/courses/{course_id}", headers=ro_headers).status_code == 200
        assert (
            client.post(
                "/api/v1/courses",
                headers=ro_headers,
                json=_sample_input("valorant", "Site Control"),
            ).status_code
            == 403
        )
        assert (
            client.post(
                f"/api/v1/courses/{course_id}/runs",
                headers=ro_headers,
                json={"stage": "plan"},
            ).status_code
            == 403
        )


def test_resume_failed_run_without_rerunning_succeeded_steps(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """E06-S02: POST /api/v1/runs/{run_id}/resume retries failed/waiting steps only."""
    monkeypatch.setenv("ONEBE_ENGINE_BACKOFF_BASE_SECONDS", "0.02")
    monkeypatch.setenv("ONEBE_ENGINE_BACKOFF_MAX_SECONDS", "0.05")
    settings = Settings(
        env=Environment.TEST,
        auth_mode=AuthMode.DEV,
        database_url=None,
        _env_file=None,
    )
    app = create_app(settings)

    # Wrap the registered InstructionalDesignAgent's model call so step `plan` fails on its first
    # run (all 3 attempts) and succeeds cleanly after resume.
    id_agent = app.state.workflow_engine.registry.get("instructional_design")
    real_run = id_agent.run
    state = {"fail_plan": True}

    def flaky_plan_run(context: Any, inputs: Any) -> Any:
        if state["fail_plan"]:
            raise RuntimeError("Simulated transient model outage")
        return real_run(context, inputs)

    object.__setattr__(id_agent, "run", flaky_plan_run)

    with TestClient(app) as client:
        headers = sign_in(client, "designer")
        created = client.post(
            "/api/v1/courses",
            headers=headers,
            json=_sample_input("bgmi", "Resilient Plan Recovery"),
        )
        assert created.status_code == 201
        course_id = created.json()["id"]

        run_res = client.post(
            f"/api/v1/courses/{course_id}/runs", headers=headers, json={"stage": "plan"}
        )
        assert run_res.status_code == 202
        run_id = run_res.json()["id"]

        # Wait up to 8s for retries to exhaust and run to fail
        failed_run = _wait_run(client, run_id, timeout=8.0)
        assert failed_run["status"] == "failed"

        # Upstream orchestrator + research succeeded in 1 attempt each
        with app.state.session_factory() as db:
            steps = {
                row.step_key: row
                for row in db.scalars(select(RunStepRow).where(RunStepRow.run_id == run_id)).all()
            }
            assert steps["orchestrator"].status == StepStatus.SUCCEEDED.value
            assert steps["orchestrator"].attempts == 1
            assert steps["research"].status == StepStatus.SUCCEEDED.value
            assert steps["research"].attempts == 1
            assert steps["plan"].status == StepStatus.FAILED.value

        # Viewer cannot resume a run
        viewer_headers = sign_in(client, "viewer")
        resume_denied = client.post(f"/api/v1/runs/{run_id}/resume", headers=viewer_headers)
        assert resume_denied.status_code == 403

        # Designer recovers the outage and resumes
        designer_headers = sign_in(client, "designer")
        state["fail_plan"] = False
        resumed = client.post(f"/api/v1/runs/{run_id}/resume", headers=designer_headers)
        assert resumed.status_code == 202, resumed.text
        settled = _wait_run(client, run_id, timeout=5.0)
        assert settled["status"] == "succeeded"

        # Succeeded upstream steps were NOT re-run
        with app.state.session_factory() as db:
            steps_after = {
                row.step_key: row
                for row in db.scalars(select(RunStepRow).where(RunStepRow.run_id == run_id)).all()
            }
            assert steps_after["orchestrator"].attempts == 1
            assert steps_after["research"].attempts == 1
            assert steps_after["plan"].status == StepStatus.SUCCEEDED.value

        assert client.get(f"/api/v1/courses/{course_id}/plan").status_code == 200
        assert build_phase3_schemas() is not None
        assert (
            build_phase3_registry(
                session_factory=app.state.session_factory,
                game_packs=app.state.game_packs,
                model=app.state.model_client,
            )
            is not None
        )


def test_plan_edit_conflict_resume_conflict_pagination_and_unique_ids(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Cover 409 conflicts, 2-page course cursor pagination, and MCQ/rubric ID uniqueness."""
    monkeypatch.setenv("ONEBE_ENGINE_BACKOFF_BASE_SECONDS", "0.02")
    monkeypatch.setenv("ONEBE_ENGINE_BACKOFF_MAX_SECONDS", "0.05")
    settings = Settings(
        env=Environment.TEST,
        auth_mode=AuthMode.DEV,
        database_url=None,
        _env_file=None,
    )
    app = create_app(settings)

    real_generate = app.state.model_client.generate_json

    def patched_generate(
        *,
        system: str,
        user: str,
        schema: dict[str, Any],
        schema_name: str,
        max_tokens: int = 2048,
        temperature: float = 0.2,
    ) -> Any:
        res = real_generate(
            system=system,
            user=user,
            schema=schema,
            schema_name=schema_name,
            max_tokens=max_tokens,
            temperature=temperature,
        )
        if schema_name == "quiz_mcq":
            res.document["options"] = [
                {**opt, "id": "a" if idx < 2 else opt["id"], "correct": idx in (1, 2)}
                for idx, opt in enumerate(res.document["options"])
            ]
        elif schema_name == "assessment_assignment":
            res.document["rubric"]["levels"] = [
                {**lvl, "id": "proficient" if idx < 2 else lvl["id"]}
                for idx, lvl in enumerate(res.document["rubric"]["levels"])
            ]
        return res

    object.__setattr__(app.state.model_client, "generate_json", patched_generate)

    with TestClient(app) as client:
        headers = sign_in(client, "designer")

        # Create 3 courses to test multi-page cursor pagination (`limit=2`)
        course_ids: list[str] = []
        for idx, game in enumerate(("bgmi", "free-fire", "valorant")):
            res = client.post(
                "/api/v1/courses",
                headers=headers,
                json=_sample_input(game, f"Pagination Course {idx + 1}"),
            )
            assert res.status_code == 201
            course_ids.append(res.json()["id"])

        page1 = client.get("/api/v1/courses", params={"limit": 2})
        assert page1.status_code == 200
        body1 = page1.json()
        _openapi_validator("CoursePage").validate(body1)
        assert len(body1["items"]) == 2
        assert body1["next_cursor"] is not None

        page2 = client.get("/api/v1/courses", params={"limit": 2, "cursor": body1["next_cursor"]})
        assert page2.status_code == 200
        body2 = page2.json()
        _openapi_validator("CoursePage").validate(body2)
        assert len(body2["items"]) == 1
        assert body2["next_cursor"] is None
        seen_ids = {item["id"] for item in [*body1["items"], *body2["items"]]}
        assert seen_ids == set(course_ids)

        cid = course_ids[0]
        plan_run_res = client.post(
            f"/api/v1/courses/{cid}/runs", headers=headers, json={"stage": "plan"}
        )
        assert plan_run_res.status_code == 202
        plan_run_id = plan_run_res.json()["id"]
        plan_run = _wait_run(client, plan_run_id)
        assert plan_run["status"] == "succeeded"
        plan_doc = client.get(f"/api/v1/courses/{cid}/plan").json()

        # Resuming a succeeded run -> 409 Conflict
        assert client.post(f"/api/v1/runs/{plan_run_id}/resume", headers=headers).status_code == 409

        # Edit plan to 2 modules, 1 lesson/module: alternates MCQ & short_answer across modules
        edited = {**plan_doc, "module_count": 2, "lessons_per_module": 1}
        assert (
            client.put(f"/api/v1/courses/{cid}/plan", headers=headers, json=edited).status_code
            == 200
        )

        full_run_res = client.post(
            f"/api/v1/courses/{cid}/runs", headers=headers, json={"stage": "full"}
        )
        assert full_run_res.status_code == 202
        full_run = _wait_run(client, full_run_res.json()["id"])
        assert full_run["status"] == "succeeded"

        items = client.get(f"/api/v1/courses/{cid}/assessment-items").json()
        assert {item["type"] for item in items} == {"multiple_choice", "short_answer", "assignment"}
        for item in items:
            if item["type"] == "multiple_choice":
                opt_ids = [opt["id"] for opt in item["options"]]
                assert len(opt_ids) == len(set(opt_ids))
                assert opt_ids == ["a", "b", "c", "d"]
                assert sum(1 for opt in item["options"] if opt["correct"]) == 1
            elif item["type"] == "assignment":
                level_ids = [lvl["id"] for lvl in item["rubric"]["levels"]]
                assert len(level_ids) == len(set(level_ids))
                for crit in item["rubric"]["criteria"]:
                    assert set(crit["descriptors"]) == set(level_ids)

        # Explicitly verify 409 on PUT /plan during an active run AND 409 resuming an older run
        with app.state.session_factory() as db:
            from datetime import timedelta

            from onebe_api.models import RunRow, new_id, utcnow

            older_failed = RunRow(
                id=new_id("run"),
                course_id=cid,
                kind="full",
                status="failed",
                telemetry={},
                created_at=utcnow() - timedelta(hours=1),
            )
            active_run = RunRow(
                id=new_id("run"),
                course_id=cid,
                kind="full",
                status="running",
                telemetry={},
                created_at=utcnow(),
            )
            db.add_all([older_failed, active_run])
            db.commit()
            try:
                conflict = client.put(f"/api/v1/courses/{cid}/plan", headers=headers, json=edited)
                assert conflict.status_code == 409
                _openapi_validator("Problem").validate(conflict.json())

                superseded = client.post(f"/api/v1/runs/{older_failed.id}/resume", headers=headers)
                assert superseded.status_code == 409
                _openapi_validator("Problem").validate(superseded.json())
            finally:
                db.delete(active_run)
                db.delete(older_failed)
                db.commit()
