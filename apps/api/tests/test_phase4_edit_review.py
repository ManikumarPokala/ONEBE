"""Phase 4 API: editing, optimistic concurrency, version diff, review flow, and export gate."""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from fastapi.testclient import TestClient

from onebe_api.models import new_id
from onebe_api.schemas import validate_document

from .conftest import sign_in
from .test_agents_and_courses import _openapi_validator, _sample_input, _wait_run


def _generate_full_course(client: TestClient) -> tuple[dict[str, str], str]:
    headers = sign_in(client, "designer")
    created = client.post(
        "/api/v1/courses",
        headers=headers,
        json=_sample_input("bgmi", "BGMI Erangel Squad Rotations Phase 4"),
    )
    assert created.status_code == 201, created.text
    course_id = created.json()["id"]

    plan_run = client.post(
        f"/api/v1/courses/{course_id}/runs", headers=headers, json={"stage": "plan"}
    )
    assert plan_run.status_code == 202
    assert _wait_run(client, plan_run.json()["id"])["status"] == "succeeded"

    plan = client.get(f"/api/v1/courses/{course_id}/plan").json()
    plan["module_count"] = 2
    plan["lessons_per_module"] = 2
    assert (
        client.put(f"/api/v1/courses/{course_id}/plan", headers=headers, json=plan).status_code
        == 200
    )

    full_run = client.post(
        f"/api/v1/courses/{course_id}/runs", headers=headers, json={"stage": "full"}
    )
    assert full_run.status_code == 202
    assert _wait_run(client, full_run.json()["id"])["status"] == "succeeded"
    return headers, course_id


def _claim_edits(doc: dict[str, Any]) -> list[dict[str, Any]]:
    edits: list[dict[str, Any]] = []
    for claim in doc.get("claims", []):
        entry: dict[str, Any] = {"text": claim["text"]}
        sids = claim.get("verification", {}).get("source_ids")
        if sids:
            entry["source_ids"] = sids
        edits.append(entry)
    return edits


def _lesson_edit_payload(lesson: dict[str, Any], **overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "base_version": lesson["meta"]["version"],
        "title": lesson["title"],
        "objective_ids": lesson["objective_ids"],
        "explanation": lesson["explanation"],
        "examples": lesson["examples"],
        "tactical_breakdowns": lesson["tactical_breakdowns"],
        "drills": lesson["drills"],
        "training_routines": lesson["training_routines"],
        "scenarios": lesson["scenarios"],
        "claims": _claim_edits(lesson),
    }
    if "estimated_minutes" in lesson:
        payload["estimated_minutes"] = lesson["estimated_minutes"]
    payload.update(overrides)
    return payload


def test_curriculum_edit_concurrency_and_lesson_edit_claims(client: TestClient) -> None:
    headers, course_id = _generate_full_course(client)
    course = client.get(f"/api/v1/courses/{course_id}").json()
    base_ver = course["meta"]["version"]

    # Reject server-owned status injection with 400
    bad_edit = client.put(
        f"/api/v1/courses/{course_id}",
        headers=headers,
        json={
            "base_version": base_ver,
            "frame": course["frame"],
            "modules": course["modules"],
            "status": "approved",
        },
    )
    assert bad_edit.status_code == 400

    # Add a new lesson and rename Module 1
    modules = deepcopy(course["modules"])
    modules[0]["title"] = "Updated Macro Openers"
    added_lesson_id = new_id("les")
    modules[0]["lessons"].append(
        {
            "id": added_lesson_id,
            "order": 3,
            "title": "Custom Zone Rotation Lab",
            "topics": ["Mid-game vehicle pathing"],
            "objective_ids": [course["frame"]["objectives"][0]["id"]],
            "estimated_minutes": 18,
        }
    )
    updated = client.put(
        f"/api/v1/courses/{course_id}",
        headers=headers,
        json={"base_version": base_ver, "frame": course["frame"], "modules": modules},
    )
    assert updated.status_code == 200, updated.text
    updated_course = updated.json()
    assert updated_course["modules"][0]["title"] == "Updated Macro Openers"
    assert updated_course["meta"]["version"] == base_ver + 1

    # Newly added starter lesson is persisted & retrievable
    added_lesson_res = client.get(f"/api/v1/courses/{course_id}/lessons/{added_lesson_id}")
    assert added_lesson_res.status_code == 200
    assert added_lesson_res.json()["title"] == "Custom Zone Rotation Lab"

    # Stale base_version returns 409 Conflict
    stale = client.put(
        f"/api/v1/courses/{course_id}",
        headers=headers,
        json={"base_version": base_ver, "frame": course["frame"], "modules": modules},
    )
    assert stale.status_code == 409

    # Edit lesson with verified game-pack source id and check server claim computation
    pack = client.get("/api/v1/game-packs/bgmi").json()
    verified_entry = next(
        e
        for e in pack["knowledge_base"]
        if e["status"] == "verified" and e["category"] not in {"scope", "ip_policy"}
    )
    unverified_entry = next(e for e in pack["knowledge_base"] if e["status"] == "unverified")

    first_les_id = updated_course["modules"][0]["lessons"][0]["id"]
    lesson = client.get(f"/api/v1/courses/{course_id}/lessons/{first_les_id}").json()

    # Reject unknown source_id and client-supplied verification objects with 400
    assert (
        client.put(
            f"/api/v1/courses/{course_id}/lessons/{first_les_id}",
            headers=headers,
            json=_lesson_edit_payload(
                lesson, claims=[{"text": "Made-up claim", "source_ids": ["kb_nonexistent_id"]}]
            ),
        ).status_code
        == 400
    )
    assert (
        client.put(
            f"/api/v1/courses/{course_id}/lessons/{first_les_id}",
            headers=headers,
            json=_lesson_edit_payload(
                lesson,
                claims=[
                    {
                        "text": "Forged",
                        "verification": {
                            "status": "verified",
                            "source_ids": [verified_entry["id"]],
                        },
                    }
                ],
            ),
        ).status_code
        == 400
    )

    edited_res = client.put(
        f"/api/v1/courses/{course_id}/lessons/{first_les_id}",
        headers=headers,
        json=_lesson_edit_payload(
            lesson,
            explanation="Updated coaching breakdown focusing on split utility timings.",
            claims=[
                {"text": verified_entry["fact"][:120], "source_ids": [verified_entry["id"]]},
                {
                    "text": "Prefer compound priority over risky ridges.",
                    "source_ids": [unverified_entry["id"]],
                },
            ],
        ),
    )
    assert edited_res.status_code == 200, edited_res.text
    edited_lesson = edited_res.json()
    assert edited_lesson["claims"][0]["verification"] == {
        "status": "verified",
        "source_ids": [verified_entry["id"]],
    }
    assert edited_lesson["claims"][1]["verification"]["status"] == "unverified"
    assert edited_lesson["meta"]["version"] == lesson["meta"]["version"] + 1

    # Version history and structured diff reflect edits cleanly
    versions = client.get(f"/api/v1/courses/{course_id}/versions").json()
    assert len(versions) >= 3
    for summary in versions:
        _openapi_validator("CourseVersionSummary").validate(summary)
    diff = client.get(
        f"/api/v1/courses/{course_id}/versions/compare",
        params={"from_version": base_ver, "to_version": versions[0]["version"]},
    )
    assert diff.status_code == 200, diff.text
    diff_doc = diff.json()
    _openapi_validator("CourseVersionDiff").validate(diff_doc)
    assert any(m["change"] == "modified" for m in diff_doc["module_changes"])
    assert any(
        les["lesson_id"] == added_lesson_id and les["change"] == "added"
        for les in diff_doc["lesson_changes"]
    )
    assert any(
        les["lesson_id"] == first_les_id and les["change"] == "modified"
        for les in diff_doc["lesson_changes"]
    )
    assert (
        client.get(
            f"/api/v1/courses/{course_id}/versions/compare",
            params={"from_version": 1, "to_version": 999},
        ).status_code
        == 404
    )


def test_assessment_crud_reorder_and_domain_review_approval_gate(client: TestClient) -> None:
    headers, course_id = _generate_full_course(client)
    course = client.get(f"/api/v1/courses/{course_id}").json()
    mod_id = course["modules"][0]["id"]
    obj_id = course["frame"]["objectives"][0]["id"]

    # Assessment CRUD + reorder
    created_item = client.post(
        f"/api/v1/courses/{course_id}/assessment-items",
        headers=headers,
        json={
            "module_id": mod_id,
            "type": "short_answer",
            "objective_ids": [obj_id],
            "difficulty": "intermediate",
            "stem": "Explain why early scouting prevents late zone pinches.",
            "model_answer": "Scouting reveals open compounds before vehicles lock lines.",
            "marking_points": ["Names timing", "Identifies compound priority"],
            "explanation": "Early scouting cuts blind rotates.",
        },
    )
    assert created_item.status_code == 201, created_item.text
    item_id = created_item.json()["id"]

    updated_item = client.put(
        f"/api/v1/courses/{course_id}/assessment-items/{item_id}",
        headers=headers,
        json={
            "base_version": 1,
            "module_id": mod_id,
            "type": "short_answer",
            "objective_ids": [obj_id],
            "difficulty": "advanced",
            "stem": "Explain how dual-scout timing prevents late zone pinches.",
            "model_answer": "Splitting scout angles secures safe compound entries.",
            "marking_points": ["Names dual-scout timing", "Identifies utility reserve"],
            "explanation": "Revised after review.",
        },
    )
    assert updated_item.status_code == 200
    assert updated_item.json()["meta"]["version"] == 2

    items_list = client.get(f"/api/v1/courses/{course_id}/assessment-items").json()
    reversed_ids = [item["id"] for item in reversed(items_list)]
    reordered = client.put(
        f"/api/v1/courses/{course_id}/assessment-items/order",
        headers=headers,
        json={"item_ids": reversed_ids},
    )
    assert reordered.status_code == 200
    assert [i["id"] for i in reordered.json()] == reversed_ids

    assert (
        client.delete(
            f"/api/v1/courses/{course_id}/assessment-items/{item_id}",
            headers=headers,
        ).status_code
        == 204
    )

    # Export is refused (409) before Domain Reviewer approval (E10-S03)
    blocked_export = client.post(f"/api/v1/courses/{course_id}/exports", headers=headers)
    assert blocked_export.status_code == 409

    # Designer cannot submit a review (403)
    assert (
        client.post(
            f"/api/v1/courses/{course_id}/reviews",
            headers=headers,
            json={"decision": "approved"},
        ).status_code
        == 403
    )

    # Reviewer requests changes -> comment required (400 if missing)
    rev_headers = sign_in(client, "reviewer")
    assert (
        client.post(
            f"/api/v1/courses/{course_id}/reviews",
            headers=rev_headers,
            json={"decision": "changes_requested"},
        ).status_code
        == 400
    )

    first_lesson_id = course["modules"][0]["lessons"][0]["id"]
    req_changes = client.post(
        f"/api/v1/courses/{course_id}/reviews",
        headers=rev_headers,
        json={
            "decision": "changes_requested",
            "comment": "Verify timing claim in Lesson 1.1.",
            "lesson_comments": [
                {"lesson_id": first_lesson_id, "comment": "Add game pack citation."}
            ],
        },
    )
    assert req_changes.status_code == 201, req_changes.text
    assert req_changes.json()["round"] == 1
    assert req_changes.json()["status"] == "changes_requested"
    assert client.get(f"/api/v1/courses/{course_id}").json()["status"] == "changes_requested"

    # Designer resubmits for review, then Reviewer approves (round 2)
    headers = sign_in(client, "designer")
    resub = client.post(f"/api/v1/courses/{course_id}/submit-review", headers=headers)
    assert resub.status_code == 200
    assert resub.json()["status"] == "in_review"

    rev_headers = sign_in(client, "reviewer")
    approved = client.post(
        f"/api/v1/courses/{course_id}/reviews",
        headers=rev_headers,
        json={"decision": "approved", "comment": "Verified for patch 4.7.0."},
    )
    assert approved.status_code == 201, approved.text
    assert approved.json()["round"] == 2
    assert approved.json()["self_approval"] is False
    qa_report = client.get(f"/api/v1/courses/{course_id}/qa-report").json()
    validate_document("qa-report", qa_report)

    # Export succeeds once approved
    headers = sign_in(client, "designer")
    exp = client.post(f"/api/v1/courses/{course_id}/exports", headers=headers)
    assert exp.status_code == 202, exp.text
    _openapi_validator("ExportJob").validate(exp.json())
    fetched_exp = client.get(f"/api/v1/exports/{exp.json()['id']}")
    assert fetched_exp.status_code == 200
    _openapi_validator("ExportJob").validate(fetched_exp.json())

    # Post-approval curriculum edit moves course back to in_review and blocks export again
    cur = client.get(f"/api/v1/courses/{course_id}").json()
    updated_frame = deepcopy(cur["frame"])
    updated_frame["title"] = f"{cur['frame']['title']} (Revised)"
    demoted = client.put(
        f"/api/v1/courses/{course_id}",
        headers=headers,
        json={
            "base_version": cur["meta"]["version"],
            "frame": updated_frame,
            "modules": cur["modules"],
        },
    )
    assert demoted.status_code == 200
    assert demoted.json()["status"] == "in_review"
    assert client.post(f"/api/v1/courses/{course_id}/exports", headers=headers).status_code == 409

    # Version diff across lifecycle records frame, lesson, and assessment changes cleanly
    versions = client.get(f"/api/v1/courses/{course_id}/versions").json()
    full_diff = client.get(
        f"/api/v1/courses/{course_id}/versions/compare",
        params={"from_version": course["meta"]["version"], "to_version": versions[0]["version"]},
    )
    assert full_diff.status_code == 200
    assert any(fc["field"] == "title" for fc in full_diff.json()["frame_changes"])


def test_rejected_course_is_final(client: TestClient) -> None:
    headers, course_id = _generate_full_course(client)
    rev_headers = sign_in(client, "reviewer")
    rejected = client.post(
        f"/api/v1/courses/{course_id}/reviews",
        headers=rev_headers,
        json={"decision": "rejected", "comment": "Outdated patch framing throughout."},
    )
    assert rejected.status_code == 201
    course = client.get(f"/api/v1/courses/{course_id}").json()
    assert course["status"] == "rejected"

    headers = sign_in(client, "designer")
    assert (
        client.put(
            f"/api/v1/courses/{course_id}",
            headers=headers,
            json={
                "base_version": course["meta"]["version"],
                "frame": course["frame"],
                "modules": course["modules"],
            },
        ).status_code
        == 409
    )
    assert (
        client.post(f"/api/v1/courses/{course_id}/submit-review", headers=headers).status_code
        == 409
    )
    assert client.post(f"/api/v1/courses/{course_id}/exports", headers=headers).status_code == 409
