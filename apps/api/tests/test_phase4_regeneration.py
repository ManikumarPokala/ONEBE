"""Phase 4 PR 2 API tests: RefinementAgent and targeted regeneration."""

from __future__ import annotations

import json
from copy import deepcopy
from typing import Any, cast

from fastapi.testclient import TestClient

from onebe_api.llm import FakeCall, FakeModelClient, ModelConfigurationError
from onebe_api.models import new_id
from onebe_api.schemas import validate_document

from .conftest import sign_in
from .test_agents_and_courses import _app, _openapi_validator, _sample_input, _wait_run
from .test_phase4_edit_review import _claim_edits, _generate_full_course, _lesson_edit_payload


def _canonical(doc: dict[str, Any]) -> str:
    return json.dumps(doc, sort_keys=True, separators=(",", ":"))


def _wait_and_validate_run(client: TestClient, run_id: str) -> dict[str, Any]:
    data = _wait_run(client, run_id)
    _openapi_validator("Run").validate(data)
    return data


def test_targeted_lesson_regeneration_preserves_untouched_and_human_edits(
    client: TestClient,
) -> None:
    headers, course_id = _generate_full_course(client)
    course = client.get(f"/api/v1/courses/{course_id}").json()
    mod0 = course["modules"][0]
    mod1 = course["modules"][1]
    target_les_id = mod0["lessons"][0]["id"]
    untouched_les_ids = [
        mod0["lessons"][1]["id"],
        mod1["lessons"][0]["id"],
        mod1["lessons"][1]["id"],
    ]

    # Designer manually edits target lesson before requesting AI regeneration.
    original_les = client.get(f"/api/v1/courses/{course_id}/lessons/{target_les_id}").json()
    edited_title = "Edited Drop Tempo & Smoke Economy"
    edit_res = client.put(
        f"/api/v1/courses/{course_id}/lessons/{target_les_id}",
        headers=headers,
        json=_lesson_edit_payload(original_les, title=edited_title),
    )
    assert edit_res.status_code == 200, edit_res.text
    edited_les_ver = edit_res.json()["meta"]["version"]

    # Snapshot canonical JSON of all untouched lessons & every assessment item before regeneration.
    untouched_lessons_before = {
        lid: _canonical(client.get(f"/api/v1/courses/{course_id}/lessons/{lid}").json())
        for lid in untouched_les_ids
    }
    assessments_before = {
        item["id"]: _canonical(item)
        for item in client.get(f"/api/v1/courses/{course_id}/assessment-items").json()
    }
    ver_before = client.get(f"/api/v1/courses/{course_id}").json()["meta"]["version"]
    fake_model = cast(FakeModelClient, _app(client).state.model_client)
    calls_before = len(fake_model.calls)

    instruction = "Emphasize throwable count discipline in early zone transitions."
    regen_res = client.post(
        f"/api/v1/courses/{course_id}/regenerations",
        headers=headers,
        json={
            "target_kind": "lesson",
            "target_id": target_les_id,
            "instructions": instruction,
        },
    )
    assert regen_res.status_code == 202, regen_res.text
    regen = _wait_and_validate_run(client, regen_res.json()["id"])
    assert regen["kind"] == "regeneration"
    assert regen["status"] == "succeeded"
    # Zero extraneous AssessmentAgent LLM calls for downstream quiz/capstone steps.
    assert len(fake_model.calls) == calls_before + 1
    assert fake_model.calls[-1].schema_name == "lesson_refine"

    by_key = {step["key"]: step for step in regen["steps"]}
    assert by_key[f"lesson:{target_les_id}:content"]["agent"] == "refinement"
    assert by_key[f"lesson:{target_les_id}:content"]["status"] == "succeeded"
    for lid in untouched_les_ids:
        assert by_key[f"lesson:{lid}:content"]["status"] == "skipped"

    updated_les = client.get(f"/api/v1/courses/{course_id}/lessons/{target_les_id}").json()
    validate_document("lesson", updated_les)
    assert updated_les["title"] == edited_title
    assert "throwable count discipline" in updated_les["explanation"]
    assert updated_les["meta"]["version"] == edited_les_ver + 1

    for lid in untouched_les_ids:
        after = _canonical(client.get(f"/api/v1/courses/{course_id}/lessons/{lid}").json())
        assert after == untouched_lessons_before[lid]

    assessments_after = {
        item["id"]: _canonical(item)
        for item in client.get(f"/api/v1/courses/{course_id}/assessment-items").json()
    }
    assert assessments_after == assessments_before

    ver_after = client.get(f"/api/v1/courses/{course_id}").json()["meta"]["version"]
    assert ver_after == ver_before + 1
    diff_res = client.get(
        f"/api/v1/courses/{course_id}/versions/compare",
        params={"from_version": ver_before, "to_version": ver_after},
    )
    assert diff_res.status_code == 200, diff_res.text
    diff = diff_res.json()
    _openapi_validator("CourseVersionDiff").validate(diff)
    assert [c["lesson_id"] for c in diff["lesson_changes"]] == [target_les_id]
    assert diff["assessment_changes"] == []


def test_targeted_assessment_and_module_regeneration_byte_identical_rest(
    client: TestClient,
) -> None:
    headers, course_id = _generate_full_course(client)
    course = client.get(f"/api/v1/courses/{course_id}").json()
    mod0 = course["modules"][0]
    mod1 = course["modules"][1]
    all_lessons = {
        les["id"]: _canonical(client.get(f"/api/v1/courses/{course_id}/lessons/{les['id']}").json())
        for mod in course["modules"]
        for les in mod["lessons"]
    }
    items = client.get(f"/api/v1/courses/{course_id}/assessment-items").json()
    mod1_quiz = next(
        item for item in items if item["module_id"] == mod1["id"] and item["type"] != "assignment"
    )
    # Attach an explicit claim on mod1_quiz to verify RefinementAgent preserves assessment claims.
    quiz_edit_body = {
        k: v for k, v in mod1_quiz.items() if k not in {"id", "course_id", "meta", "claims"}
    }
    quiz_edit_body["base_version"] = mod1_quiz["meta"]["version"]
    quiz_edit_body["claims"] = [{"text": "BGMI smoke grenade fuse timing claim awaits check."}]
    edited_quiz = client.put(
        f"/api/v1/courses/{course_id}/assessment-items/{mod1_quiz['id']}",
        headers=headers,
        json=quiz_edit_body,
    )
    assert edited_quiz.status_code == 200, edited_quiz.text
    mod1_quiz = edited_quiz.json()
    items = client.get(f"/api/v1/courses/{course_id}/assessment-items").json()
    items_before = {item["id"]: _canonical(item) for item in items}
    mod1_quiz_ver = mod1_quiz["meta"]["version"]

    # 1. Targeted assessment_item regeneration: touches ONLY mod1_quiz
    a_regen = client.post(
        f"/api/v1/courses/{course_id}/regenerations",
        headers=headers,
        json={
            "target_kind": "assessment_item",
            "target_id": mod1_quiz["id"],
            "instructions": "Add sharper utility trade framing in feedback.",
        },
    )
    assert a_regen.status_code == 202, a_regen.text
    a_run = _wait_and_validate_run(client, a_regen.json()["id"])
    assert a_run["status"] == "succeeded"

    for lid, canonical_before in all_lessons.items():
        assert _canonical(client.get(f"/api/v1/courses/{course_id}/lessons/{lid}").json()) == (
            canonical_before
        )
    items_after_a = {
        item["id"]: item
        for item in client.get(f"/api/v1/courses/{course_id}/assessment-items").json()
    }
    for iid, canonical_before in items_before.items():
        if iid == mod1_quiz["id"]:
            assert "utility trade framing" in items_after_a[iid]["explanation"]
            assert items_after_a[iid]["meta"]["version"] == mod1_quiz_ver + 1
            assert items_after_a[iid]["claims"][0]["text"] == (
                "BGMI smoke grenade fuse timing claim awaits check."
            )
        else:
            assert _canonical(items_after_a[iid]) == canonical_before

    # 2. Targeted module regeneration on mod0: leaves mod1 lessons & assessments byte-identical
    mod1_lessons_before = {
        les["id"]: _canonical(client.get(f"/api/v1/courses/{course_id}/lessons/{les['id']}").json())
        for les in mod1["lessons"]
    }
    mod1_items_before = {
        iid: _canonical(item)
        for iid, item in items_after_a.items()
        if item["module_id"] == mod1["id"]
    }

    m_regen = client.post(
        f"/api/v1/courses/{course_id}/regenerations",
        headers=headers,
        json={
            "target_kind": "module",
            "target_id": mod0["id"],
            "instructions": "Prioritize early compound callout cadence across module 1.",
        },
    )
    assert m_regen.status_code == 202, m_regen.text
    m_run = _wait_and_validate_run(client, m_regen.json()["id"])
    assert m_run["status"] == "succeeded"

    for les in mod0["lessons"]:
        mod0_les = client.get(f"/api/v1/courses/{course_id}/lessons/{les['id']}").json()
        assert "early compound callout cadence" in mod0_les["explanation"]

    for lid, canonical_before in mod1_lessons_before.items():
        assert _canonical(client.get(f"/api/v1/courses/{course_id}/lessons/{lid}").json()) == (
            canonical_before
        )
    items_after_m = {
        item["id"]: item
        for item in client.get(f"/api/v1/courses/{course_id}/assessment-items").json()
    }
    for iid, canonical_before in mod1_items_before.items():
        assert _canonical(items_after_m[iid]) == canonical_before


def test_course_regeneration_and_status_transitions(client: TestClient) -> None:
    headers, course_id = _generate_full_course(client)
    course = client.get(f"/api/v1/courses/{course_id}").json()
    les_id = course["modules"][0]["lessons"][0]["id"]

    # Case A: changes_requested preserves status across targeted regeneration until submit-review
    rev_headers = sign_in(client, "reviewer")
    assert (
        client.post(
            f"/api/v1/courses/{course_id}/reviews",
            headers=rev_headers,
            json={"decision": "changes_requested", "comment": "Clarify utility timing cues."},
        ).status_code
        == 201
    )
    headers = sign_in(client, "designer")
    regen_cr = client.post(
        f"/api/v1/courses/{course_id}/regenerations",
        headers=headers,
        json={
            "target_kind": "lesson",
            "target_id": les_id,
            "instructions": "Clarify utility timing cues.",
        },
    )
    assert regen_cr.status_code == 202
    assert _wait_and_validate_run(client, regen_cr.json()["id"])["status"] == "succeeded"
    after_cr = client.get(f"/api/v1/courses/{course_id}").json()
    assert after_cr["status"] == "changes_requested"

    assert (
        client.post(f"/api/v1/courses/{course_id}/submit-review", headers=headers).status_code
        == 200
    )

    # Case B: approved -> regenerate course -> demotes back to in_review & resets review status
    rev_headers = sign_in(client, "reviewer")
    assert (
        client.post(
            f"/api/v1/courses/{course_id}/reviews",
            headers=rev_headers,
            json={"decision": "approved", "comment": "Verified mechanics and callouts."},
        ).status_code
        == 201
    )
    headers = sign_in(client, "designer")
    c_regen = client.post(
        f"/api/v1/courses/{course_id}/regenerations",
        headers=headers,
        json={
            "target_kind": "course",
            "target_id": course_id,
            "instructions": "Tighten pacing summary for ranked tournament prep.",
        },
    )
    assert c_regen.status_code == 202, c_regen.text
    c_run = _wait_and_validate_run(client, c_regen.json()["id"])
    assert c_run["status"] == "succeeded"

    course_after = client.get(f"/api/v1/courses/{course_id}").json()
    assert course_after["status"] == "in_review"
    assert "ranked tournament prep" in course_after["frame"]["description"]
    qa_after = client.get(f"/api/v1/courses/{course_id}/qa-report").json()
    assert qa_after["review"]["status"] == "pending"
    assert qa_after["review"]["round"] == 2


def test_regeneration_guards_and_cross_ref_fixes(client: TestClient) -> None:
    headers, course_id = _generate_full_course(client)
    course = client.get(f"/api/v1/courses/{course_id}").json()
    mod0 = course["modules"][0]
    mod1 = course["modules"][1]
    mod0_les_id = mod0["lessons"][0]["id"]
    mod1_les_id = mod1["lessons"][0]["id"]

    # Draft course cannot regenerate yet (409)
    draft_res = client.post(
        "/api/v1/courses",
        headers=headers,
        json=_sample_input("valorant", "VALORANT Draft Check"),
    )
    assert draft_res.status_code == 201
    draft_id = draft_res.json()["id"]
    assert (
        client.post(
            f"/api/v1/courses/{draft_id}/regenerations",
            headers=headers,
            json={"target_kind": "course", "target_id": draft_id},
        ).status_code
        == 409
    )

    # Missing scene ID returns 404 once Phase 5 scene regeneration is active
    assert (
        client.post(
            f"/api/v1/courses/{course_id}/regenerations",
            headers=headers,
            json={"target_kind": "scene", "target_id": new_id("scn")},
        ).status_code
        == 404
    )

    # Validation errors (400) and missing targets (404)
    assert (
        client.post(
            f"/api/v1/courses/{course_id}/regenerations",
            headers=headers,
            json={"target_kind": "lesson", "target_id": mod0_les_id, "instructions": "   "},
        ).status_code
        == 400
    )
    assert (
        client.post(
            f"/api/v1/courses/{course_id}/regenerations",
            headers=headers,
            json={"target_kind": "lesson", "target_id": new_id("les")},
        ).status_code
        == 404
    )
    assert (
        client.post(
            f"/api/v1/courses/{course_id}/regenerations",
            headers=headers,
            json={"target_kind": "module", "target_id": new_id("mod")},
        ).status_code
        == 404
    )

    # Non-designer role forbidden (403)
    rev_headers = sign_in(client, "reviewer")
    assert (
        client.post(
            f"/api/v1/courses/{course_id}/regenerations",
            headers=rev_headers,
            json={"target_kind": "lesson", "target_id": mod0_les_id},
        ).status_code
        == 403
    )

    # Nit 1 regression: assessment referencing lesson from DIFFERENT module -> 400
    headers = sign_in(client, "designer")
    bad_item = client.post(
        f"/api/v1/courses/{course_id}/assessment-items",
        headers=headers,
        json={
            "module_id": mod0["id"],
            "lesson_id": mod1_les_id,
            "type": "short_answer",
            "difficulty": "intermediate",
            "objective_ids": [course["frame"]["objectives"][0]["id"]],
            "stem": "Explain cross-module rotation principles.",
            "model_answer": "Coordinate utility timings cleanly.",
            "marking_points": ["Names timing cue"],
            "explanation": "Short answer rationale.",
        },
    )
    assert bad_item.status_code == 400
    assert "belongs to module" in bad_item.json()["errors"][0]["message"]

    # Nit 2 regression: adding a lesson ID already owned by another course returns 400.
    draft_plan_run = client.post(
        f"/api/v1/courses/{draft_id}/runs", headers=headers, json={"stage": "plan"}
    )
    assert draft_plan_run.status_code == 202
    assert _wait_and_validate_run(client, draft_plan_run.json()["id"])["status"] == "succeeded"
    draft_plan = client.get(f"/api/v1/courses/{draft_id}/plan").json()
    draft_plan["module_count"] = 1
    draft_plan["lessons_per_module"] = 1
    assert (
        client.put(f"/api/v1/courses/{draft_id}/plan", headers=headers, json=draft_plan).status_code
        == 200
    )
    draft_full = client.post(
        f"/api/v1/courses/{draft_id}/runs", headers=headers, json={"stage": "full"}
    )
    assert draft_full.status_code == 202
    assert _wait_and_validate_run(client, draft_full.json()["id"])["status"] == "succeeded"
    draft_course = client.get(f"/api/v1/courses/{draft_id}").json()
    collide_modules = deepcopy(draft_course["modules"])
    collide_modules[0]["lessons"].append(
        {
            "id": mod0_les_id,
            "order": len(collide_modules[0]["lessons"]) + 1,
            "title": "Cross-Course Lesson ID Collision",
            "topics": ["Collision test"],
            "objective_ids": [draft_course["frame"]["objectives"][0]["id"]],
            "estimated_minutes": 15,
        }
    )
    collide_res = client.put(
        f"/api/v1/courses/{draft_id}",
        headers=headers,
        json={
            "base_version": draft_course["meta"]["version"],
            "frame": draft_course["frame"],
            "modules": collide_modules,
        },
    )
    assert collide_res.status_code == 400
    assert "already exists" in collide_res.json()["errors"][0]["message"]

    # Manual lesson not from a generation run returns 409 when targeted directly,
    # whereas regenerating its parent module updates sibling generated items cleanly.
    manual_les_id = new_id("les")
    edited_modules = deepcopy(course["modules"])
    edited_modules[0]["lessons"].append(
        {
            "id": manual_les_id,
            "order": len(edited_modules[0]["lessons"]) + 1,
            "title": "Manually Added Smoke Timing Lesson",
            "topics": ["Smoke fades"],
            "objective_ids": [course["frame"]["objectives"][0]["id"]],
            "estimated_minutes": 15,
        }
    )
    up_res = client.put(
        f"/api/v1/courses/{course_id}",
        headers=headers,
        json={
            "base_version": course["meta"]["version"],
            "frame": course["frame"],
            "modules": edited_modules,
        },
    )
    assert up_res.status_code == 200, up_res.text

    assert (
        client.post(
            f"/api/v1/courses/{course_id}/regenerations",
            headers=headers,
            json={"target_kind": "lesson", "target_id": manual_les_id},
        ).status_code
        == 409
    )

    # Rejected course cannot regenerate (409)
    rev_headers = sign_in(client, "reviewer")
    assert (
        client.post(
            f"/api/v1/courses/{course_id}/reviews",
            headers=rev_headers,
            json={"decision": "rejected", "comment": "Wrong patch baseline."},
        ).status_code
        == 201
    )
    headers = sign_in(client, "designer")
    assert (
        client.post(
            f"/api/v1/courses/{course_id}/regenerations",
            headers=headers,
            json={"target_kind": "lesson", "target_id": mod0_les_id},
        ).status_code
        == 409
    )


def test_course_regeneration_after_curriculum_edits_and_long_title(client: TestClient) -> None:
    headers, course_id = _generate_full_course(client)
    course = client.get(f"/api/v1/courses/{course_id}").json()
    mod0 = deepcopy(course["modules"][0])
    mod1 = deepcopy(course["modules"][1])
    kept_les_id = mod0["lessons"][0]["id"]
    moved_les = deepcopy(mod1["lessons"][0])
    deleted_les_id = mod1["lessons"][1]["id"]
    manual_les_id = new_id("les")

    # Manually edit kept_les_id and verify its manual content survives target_kind='course'.
    kept_les = client.get(f"/api/v1/courses/{course_id}/lessons/{kept_les_id}").json()
    kept_edit = client.put(
        f"/api/v1/courses/{course_id}/lessons/{kept_les_id}",
        headers=headers,
        json=_lesson_edit_payload(
            kept_les,
            explanation="Designer-authored manual tactical explanation that must remain intact.",
        ),
    )
    assert kept_edit.status_code == 200
    kept_canonical_before = _canonical(kept_edit.json())

    # Manually edit a quiz and verify it stays intact on target_kind='course'.
    items = client.get(f"/api/v1/courses/{course_id}/assessment-items").json()
    quiz = next(i for i in items if i["lesson_id"] == kept_les_id)
    quiz_edit = client.put(
        f"/api/v1/courses/{course_id}/assessment-items/{quiz['id']}",
        headers=headers,
        json={
            "base_version": quiz["meta"]["version"],
            "module_id": quiz["module_id"],
            "lesson_id": quiz["lesson_id"],
            "type": quiz["type"],
            "difficulty": quiz["difficulty"],
            "objective_ids": quiz["objective_ids"],
            "stem": "Designer-edited custom stem preserved across course regeneration.",
            "options": quiz["options"],
            "explanation": quiz["explanation"],
            "claims": _claim_edits(quiz),
        },
    )
    assert quiz_edit.status_code == 200
    quiz_canonical_before = _canonical(quiz_edit.json())

    # Apply curriculum edits: 120-char module title, moved lesson, deleted lesson, manual lesson.
    long_title = "Advanced Squad Macro Coordination " + "X" * 80
    assert len(long_title) > 100
    mod0["title"] = long_title
    moved_les["order"] = len(mod0["lessons"]) + 1
    mod0["lessons"].append(moved_les)
    mod1["lessons"] = [
        {
            "id": manual_les_id,
            "order": 1,
            "title": "Manual Added Module 2 Starter Lesson",
            "topics": ["Mid-game rotations"],
            "objective_ids": [course["frame"]["objectives"][0]["id"]],
            "estimated_minutes": 15,
        }
    ]
    latest_course = client.get(f"/api/v1/courses/{course_id}").json()
    cur_res = client.put(
        f"/api/v1/courses/{course_id}",
        headers=headers,
        json={
            "base_version": latest_course["meta"]["version"],
            "frame": latest_course["frame"],
            "modules": [mod0, mod1],
        },
    )
    assert cur_res.status_code == 200, cur_res.text

    c_regen = client.post(
        f"/api/v1/courses/{course_id}/regenerations",
        headers=headers,
        json={
            "target_kind": "course",
            "target_id": course_id,
            "instructions": "Sharpen tournament macro framing across course summary.",
        },
    )
    assert c_regen.status_code == 202, c_regen.text
    c_run = _wait_and_validate_run(client, c_regen.json()["id"])
    assert c_run["status"] == "succeeded", c_run

    updated_course = client.get(f"/api/v1/courses/{course_id}").json()
    validate_document("course", updated_course)
    assert "tournament macro framing" in updated_course["frame"]["description"]
    assert all(len(stage["stage"]) <= 100 for stage in updated_course["frame"]["pathway"])
    all_les_ids = {les["id"] for mod in updated_course["modules"] for les in mod["lessons"]}
    assert deleted_les_id not in all_les_ids
    assert moved_les["id"] in {les["id"] for les in updated_course["modules"][0]["lessons"]}
    assert manual_les_id in all_les_ids

    assert _canonical(client.get(f"/api/v1/courses/{course_id}/lessons/{kept_les_id}").json()) == (
        kept_canonical_before
    )
    after_quiz = next(
        i
        for i in client.get(f"/api/v1/courses/{course_id}/assessment-items").json()
        if i["id"] == quiz["id"]
    )
    assert _canonical(after_quiz) == quiz_canonical_before


def test_regeneration_failure_resume_csrf_and_cross_course_isolation(
    client: TestClient,
) -> None:
    _, course_id = _generate_full_course(client)
    headers, other_course_id = _generate_full_course(client)
    course = client.get(f"/api/v1/courses/{course_id}").json()
    other_course = client.get(f"/api/v1/courses/{other_course_id}").json()
    les_id = course["modules"][0]["lessons"][0]["id"]
    mod_id = course["modules"][0]["id"]

    # Missing CSRF token -> 403
    no_csrf_headers = (
        {"Authorization": headers["Authorization"]} if "Authorization" in headers else {}
    )
    assert (
        client.post(
            f"/api/v1/courses/{course_id}/regenerations",
            headers=no_csrf_headers,
            json={"target_kind": "lesson", "target_id": les_id},
        ).status_code
        == 403
    )

    # Cross-course target IDs return 404
    other_les_id = other_course["modules"][0]["lessons"][0]["id"]
    other_mod_id = other_course["modules"][0]["id"]
    other_items = client.get(f"/api/v1/courses/{other_course_id}/assessment-items").json()
    other_item_id = other_items[0]["id"]
    for kind, tid in (
        ("course", other_course_id),
        ("module", other_mod_id),
        ("lesson", other_les_id),
        ("assessment_item", other_item_id),
    ):
        assert (
            client.post(
                f"/api/v1/courses/{course_id}/regenerations",
                headers=headers,
                json={"target_kind": kind, "target_id": tid},
            ).status_code
            == 404
        )

    # Manually created ungenerated assessment_item returns 409 on direct regeneration
    manual_item = client.post(
        f"/api/v1/courses/{course_id}/assessment-items",
        headers=headers,
        json={
            "module_id": mod_id,
            "type": "short_answer",
            "difficulty": "beginner",
            "objective_ids": [course["frame"]["objectives"][0]["id"]],
            "stem": "Manual question without generation history.",
            "model_answer": "Sample model answer.",
            "marking_points": ["Clear explanation"],
            "explanation": "Manual explanation.",
        },
    )
    assert manual_item.status_code == 201
    assert (
        client.post(
            f"/api/v1/courses/{course_id}/regenerations",
            headers=headers,
            json={"target_kind": "assessment_item", "target_id": manual_item.json()["id"]},
        ).status_code
        == 409
    )

    # Approve first, then trigger a one-shot failed regeneration -> status restores to approved,
    # and resuming succeeds (approved -> in_review, round=1, review.status='pending').
    rev_headers = sign_in(client, "reviewer")
    assert (
        client.post(
            f"/api/v1/courses/{course_id}/reviews",
            headers=rev_headers,
            json={"decision": "approved", "comment": "Initial approval."},
        ).status_code
        == 201
    )
    headers = sign_in(client, "designer")
    fake_model = cast(FakeModelClient, _app(client).state.model_client)
    orig_lesson_refine = fake_model._responses["lesson_refine"]

    def _fail_once(call: FakeCall) -> dict[str, Any]:
        del call
        raise ModelConfigurationError("simulated one-shot failure")

    fake_model.respond("lesson_refine", _fail_once)
    try:
        failed_res = client.post(
            f"/api/v1/courses/{course_id}/regenerations",
            headers=headers,
            json={
                "target_kind": "lesson",
                "target_id": les_id,
                "instructions": "Recoverable failure drill check.",
            },
        )
        assert failed_res.status_code == 202
        failed_run = _wait_and_validate_run(client, failed_res.json()["id"])
        assert failed_run["status"] == "failed"
    finally:
        fake_model.respond("lesson_refine", orig_lesson_refine)

    # Course status restored cleanly to approved after failed regeneration.
    assert client.get(f"/api/v1/courses/{course_id}").json()["status"] == "approved"

    resumed_res = client.post(
        f"/api/v1/runs/{failed_run['id']}/resume",
        headers=headers,
    )
    assert resumed_res.status_code == 202, resumed_res.text
    resumed_run = _wait_and_validate_run(client, resumed_res.json()["id"])
    assert resumed_run["status"] == "succeeded"

    after_resume = client.get(f"/api/v1/courses/{course_id}").json()
    assert after_resume["status"] == "in_review"
    qa_after_resume = client.get(f"/api/v1/courses/{course_id}/qa-report").json()
    assert qa_after_resume["review"]["status"] == "pending"
    assert qa_after_resume["review"]["round"] == 1

    # Active run conflict: while another regeneration is queued/running (pause inline runner),
    # second POST /regenerations returns 409.
    runner = _app(client).state.run_runner
    orig_schedule = runner.schedule
    runner.schedule = lambda _run_id: None
    try:
        queued_res = client.post(
            f"/api/v1/courses/{course_id}/regenerations",
            headers=headers,
            json={"target_kind": "lesson", "target_id": les_id},
        )
        assert queued_res.status_code == 202
        conflict_res = client.post(
            f"/api/v1/courses/{course_id}/regenerations",
            headers=headers,
            json={"target_kind": "lesson", "target_id": les_id},
        )
        assert conflict_res.status_code == 409
    finally:
        runner.schedule = orig_schedule
        orig_schedule(queued_res.json()["id"])
    assert _wait_and_validate_run(client, queued_res.json()["id"])["status"] == "succeeded"
