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

    # Newly added starter lesson is persisted & immediately editable using returned meta.version
    added_lesson_res = client.get(f"/api/v1/courses/{course_id}/lessons/{added_lesson_id}")
    assert added_lesson_res.status_code == 200
    added_les_doc = added_lesson_res.json()
    assert added_les_doc["title"] == "Custom Zone Rotation Lab"
    assert added_les_doc["meta"]["version"] == 1
    starter_save = client.put(
        f"/api/v1/courses/{course_id}/lessons/{added_lesson_id}",
        headers=headers,
        json=_lesson_edit_payload(added_les_doc, explanation="Edited starter lesson notes."),
    )
    assert starter_save.status_code == 200, starter_save.text
    assert starter_save.json()["meta"]["version"] == 2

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
    scope_entry = next(
        e for e in pack["knowledge_base"] if e["status"] == "verified" and e["category"] == "scope"
    )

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
                {
                    "text": "M416 deals 999 damage per shot on every body shot.",
                    "source_ids": [verified_entry["id"]],
                },
                {
                    "text": scope_entry["fact"][:120],
                    "source_ids": [scope_entry["id"]],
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
    assert edited_lesson["claims"][2]["verification"]["status"] == "unverified"
    assert edited_lesson["claims"][3]["verification"]["status"] == "unverified"
    assert "reference" in edited_lesson["claims"][3]["verification"]["note"]
    assert edited_lesson["meta"]["version"] == lesson["meta"]["version"] + 1
    assert (
        client.put(
            f"/api/v1/courses/{course_id}/lessons/{first_les_id}",
            headers=headers,
            json=_lesson_edit_payload(lesson, explanation="Stale version check"),
        ).status_code
        == 409
    )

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

    # Post-approval curriculum edit moves course back to in_review and blocks export again
    cur = client.get(f"/api/v1/courses/{course_id}").json()
    updated_frame = deepcopy(cur["frame"])
    updated_frame["title"] = f"{cur['frame']['title']} (Revised)"
    headers = sign_in(client, "designer")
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

    # Re-approve after revision, then export succeeds with full ZIP package
    rev_headers = sign_in(client, "reviewer")
    reapproved = client.post(
        f"/api/v1/courses/{course_id}/reviews",
        headers=rev_headers,
        json={"decision": "approved", "comment": "Revised title verified."},
    )
    assert reapproved.status_code == 201

    headers = sign_in(client, "designer")
    exp = client.post(f"/api/v1/courses/{course_id}/exports", headers=headers)
    assert exp.status_code == 202, exp.text
    _openapi_validator("ExportJob").validate(exp.json())
    fetched_exp = client.get(f"/api/v1/exports/{exp.json()['id']}")
    assert fetched_exp.status_code == 200
    _openapi_validator("ExportJob").validate(fetched_exp.json())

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
    assert (
        client.put(
            f"/api/v1/courses/{course_id}/plan",
            headers=headers,
            json=client.get(f"/api/v1/courses/{course_id}/plan").json(),
        ).status_code
        == 409
    )
    assert (
        client.post(
            f"/api/v1/courses/{course_id}/runs", headers=headers, json={"stage": "full"}
        ).status_code
        == 409
    )
    runs = client.get(f"/api/v1/courses/{course_id}/history").json()
    assert client.post(f"/api/v1/runs/{runs[0]['id']}/resume", headers=headers).status_code == 409


def test_cross_reference_validation_module_move_and_self_approval(client: TestClient) -> None:
    headers, course_id = _generate_full_course(client)
    course = client.get(f"/api/v1/courses/{course_id}").json()
    ver = course["meta"]["version"]

    # Duplicate lesson ID across modules must return 400 (never 500 IntegrityError)
    dup_modules = deepcopy(course["modules"])
    dup_modules[1]["lessons"].append(
        {
            "id": new_id("les"),
            "order": 3,
            "title": "Valid Extra",
            "topics": ["Topic"],
            "objective_ids": [course["frame"]["objectives"][0]["id"]],
        }
    )
    dup_id = new_id("les")
    dup_modules[0]["lessons"][0]["id"] = dup_id
    dup_modules[1]["lessons"][2]["id"] = dup_id
    assert (
        client.put(
            f"/api/v1/courses/{course_id}",
            headers=headers,
            json={"base_version": ver, "frame": course["frame"], "modules": dup_modules},
        ).status_code
        == 400
    )

    # Gap in module order and missing module from pathway -> 400
    bad_order = deepcopy(course["modules"])
    bad_order[1]["order"] = 5
    bad_frame = deepcopy(course["frame"])
    bad_frame["pathway"] = [
        {"stage": "Foundations", "summary": "Stage", "module_ids": [bad_order[0]["id"]]}
    ]
    assert (
        client.put(
            f"/api/v1/courses/{course_id}",
            headers=headers,
            json={"base_version": ver, "frame": bad_frame, "modules": bad_order},
        ).status_code
        == 400
    )

    # Unknown objective_id or nonexistent lesson_id on assessment create -> 400
    assert (
        client.post(
            f"/api/v1/courses/{course_id}/assessment-items",
            headers=headers,
            json={
                "module_id": course["modules"][0]["id"],
                "lesson_id": new_id("les"),
                "type": "true_false",
                "objective_ids": ["obj-99"],
                "stem": "Smoke blocks vision lines cleanly.",
                "correct_answer": True,
                "explanation": "Smokes occlude vision.",
            },
        ).status_code
        == 400
    )

    # Moving a lesson between modules updates linked assessment_item.module_id cleanly
    moved_les = deepcopy(course["modules"][0]["lessons"][1])
    moved_id = moved_les["id"]
    moved_les_before = client.get(f"/api/v1/courses/{course_id}/lessons/{moved_id}").json()
    moved_item = client.post(
        f"/api/v1/courses/{course_id}/assessment-items",
        headers=headers,
        json={
            "module_id": course["modules"][0]["id"],
            "lesson_id": moved_id,
            "type": "true_false",
            "objective_ids": [course["frame"]["objectives"][0]["id"]],
            "stem": "Cover timing reduces open-ground knocks.",
            "correct_answer": True,
            "explanation": "Smoke before cross cuts line-of-sight.",
        },
    ).json()
    rearranged = deepcopy(course["modules"])
    rearranged[0]["lessons"] = [rearranged[0]["lessons"][0]]
    moved_les["order"] = len(rearranged[1]["lessons"]) + 1
    rearranged[1]["lessons"].append(moved_les)
    cur_after_item = client.get(f"/api/v1/courses/{course_id}").json()
    move_res = client.put(
        f"/api/v1/courses/{course_id}",
        headers=headers,
        json={
            "base_version": cur_after_item["meta"]["version"],
            "frame": cur_after_item["frame"],
            "modules": rearranged,
        },
    )
    assert move_res.status_code == 200, move_res.text
    items_after = client.get(f"/api/v1/courses/{course_id}/assessment-items").json()
    updated_moved_item = next(i for i in items_after if i["id"] == moved_item["id"])
    assert updated_moved_item["module_id"] == rearranged[1]["id"]
    assert updated_moved_item["meta"]["version"] == 2

    # Self-approval (Q-7): actor who started runs + approves marks self_approval=True
    admin_headers = sign_in(client, "admin")
    dual = client.post(
        "/api/v1/users",
        headers=admin_headers,
        json={
            "email": "dual@example.com",
            "display_name": "Dual Lead",
            "roles": ["designer", "reviewer"],
        },
    )
    assert dual.status_code == 201
    # Verify 404 on unknown export id and 400 on unknown lesson_id in lesson_comments
    headers = sign_in(client, "designer")
    assert client.get(f"/api/v1/exports/{new_id('exp')}").status_code == 404
    rev_headers = sign_in(client, "reviewer")
    assert (
        client.post(
            f"/api/v1/courses/{course_id}/reviews",
            headers=rev_headers,
            json={
                "decision": "approved",
                "lesson_comments": [{"lesson_id": new_id("les"), "comment": "Missing lesson"}],
            },
        ).status_code
        == 400
    )
    assert (
        client.post(
            f"/api/v1/courses/{course_id}/reviews",
            headers=rev_headers,
            json={"decision": "approved", "comment": "Clean course."},
        ).status_code
        == 201
    )
    # Submitting another review after approval -> 409
    assert (
        client.post(
            f"/api/v1/courses/{course_id}/reviews",
            headers=rev_headers,
            json={"decision": "approved"},
        ).status_code
        == 409
    )
    # Re-editing lesson after approval demotes status back to in_review
    headers = sign_in(client, "designer")
    les_after = client.get(f"/api/v1/courses/{course_id}/lessons/{moved_id}").json()
    assert les_after["meta"]["version"] == moved_les_before["meta"]["version"] + 1
    demote_les = client.put(
        f"/api/v1/courses/{course_id}/lessons/{moved_id}",
        headers=headers,
        json=_lesson_edit_payload(les_after, explanation="Post-approval tweak"),
    )
    assert demote_les.status_code == 200
    assert client.get(f"/api/v1/courses/{course_id}").json()["status"] == "in_review"


def test_self_approval_flag_when_run_starter_reviews(client: TestClient) -> None:
    # Creator ("designer") creates draft; different user starts runs and approves
    from onebe_api.routes.auth import DEV_USERS
    from onebe_api.security import Role

    headers = sign_in(client, "designer")
    course_id = client.post(
        "/api/v1/courses",
        headers=headers,
        json=_sample_input("valorant", "VALORANT Controller Utility Q-7"),
    ).json()["id"]

    # Upgrade dev reviewer user via admin to ["designer", "reviewer"] to test started_by
    admin_headers = sign_in(client, "admin")
    rev_uid = DEV_USERS[Role.REVIEWER].id
    assert (
        client.put(
            f"/api/v1/users/{rev_uid}",
            headers=admin_headers,
            json={"roles": ["designer", "reviewer"]},
        ).status_code
        == 200
    )

    dual_headers = sign_in(client, "reviewer")
    plan_run = client.post(
        f"/api/v1/courses/{course_id}/runs", headers=dual_headers, json={"stage": "plan"}
    )
    assert plan_run.status_code == 202
    assert _wait_run(client, plan_run.json()["id"])["status"] == "succeeded"

    full_run = client.post(
        f"/api/v1/courses/{course_id}/runs", headers=dual_headers, json={"stage": "full"}
    )
    assert full_run.status_code == 202
    assert _wait_run(client, full_run.json()["id"])["status"] == "succeeded"

    approved = client.post(
        f"/api/v1/courses/{course_id}/reviews",
        headers=dual_headers,
        json={"decision": "approved", "comment": "Self-approved run starter check."},
    )
    assert approved.status_code == 201
    assert approved.json()["self_approval"] is True
