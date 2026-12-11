"""Course version snapshots, history listing, and structured version comparison (E09-S04)."""

from __future__ import annotations

import json
from collections.abc import Mapping
from copy import deepcopy
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from onebe_api.models import CourseRow, CourseVersionRow, UserRow, utcnow


class VersionNotFoundError(LookupError):
    """Raised when a requested course version snapshot does not exist."""


def _iso_utc(dt: datetime) -> str:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC).isoformat().replace("+00:00", "Z")


def build_course_snapshot(
    *,
    course_doc: dict[str, Any] | None,
    lessons: Mapping[str, dict[str, Any]],
    assessment_items: Mapping[str, dict[str, Any]],
    qa_report: dict[str, Any] | None = None,
    status: str | None = None,
) -> dict[str, Any]:
    """Serialize complete course artifacts into a self-contained version snapshot."""
    resolved_status = status or (str(course_doc["status"]) if course_doc else "draft")
    return {
        "status": resolved_status,
        "course": deepcopy(course_doc) if course_doc is not None else None,
        "lessons": {lid: deepcopy(doc) for lid, doc in lessons.items()},
        "assessment_items": {iid: deepcopy(doc) for iid, doc in assessment_items.items()},
        "qa_report": deepcopy(qa_report) if qa_report is not None else None,
        "lesson_count": len(lessons),
        "assessment_count": len(assessment_items),
    }


def record_course_version(
    session: Session,
    *,
    course: CourseRow,
    actor_id: str | None,
    reason: str,
    lessons: Mapping[str, dict[str, Any]],
    assessment_items: Mapping[str, dict[str, Any]],
) -> CourseVersionRow:
    """Append an immutable snapshot for the current `course.version`."""
    row = CourseVersionRow(
        course_id=course.id,
        version=course.version,
        snapshot=build_course_snapshot(
            course_doc=course.course_doc,
            lessons=lessons,
            assessment_items=assessment_items,
            qa_report=course.qa_report_doc,
            status=course.status,
        ),
        actor_id=actor_id,
        reason=reason,
        created_at=utcnow(),
    )
    session.add(row)
    return row


def list_version_summaries(session: Session, course_id: str) -> list[dict[str, Any]]:
    """Return all recorded version snapshots for a course, newest first."""
    rows = session.scalars(
        select(CourseVersionRow)
        .where(CourseVersionRow.course_id == course_id)
        .order_by(desc(CourseVersionRow.version), desc(CourseVersionRow.id))
    ).all()
    actor_ids = {row.actor_id for row in rows if row.actor_id}
    actor_names: dict[str, str] = {}
    if actor_ids:
        for uid, name in session.execute(
            select(UserRow.id, UserRow.display_name).where(UserRow.id.in_(actor_ids))
        ).all():
            actor_names[str(uid)] = str(name)

    summaries: list[dict[str, Any]] = []
    for row in rows:
        snap = row.snapshot if isinstance(row.snapshot, dict) else {}
        item: dict[str, Any] = {
            "version": int(row.version),
            "reason": str(row.reason),
            "actor_id": row.actor_id,
            "actor_name": actor_names.get(row.actor_id) if row.actor_id else None,
            "created_at": _iso_utc(row.created_at),
        }
        status_val = snap.get("status")
        if isinstance(status_val, str) and status_val.strip():
            item["status"] = status_val
        elif isinstance(snap.get("course"), dict) and isinstance(snap["course"].get("status"), str):
            item["status"] = snap["course"]["status"]
        if isinstance(snap.get("lesson_count"), int):
            item["lesson_count"] = snap["lesson_count"]
        elif isinstance(snap.get("lessons"), dict):
            item["lesson_count"] = len(snap["lessons"])
        if isinstance(snap.get("assessment_count"), int):
            item["assessment_count"] = snap["assessment_count"]
        elif isinstance(snap.get("assessment_items"), dict):
            item["assessment_count"] = len(snap["assessment_items"])
        summaries.append(item)
    return summaries


def _display_value(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        return text if len(text) <= 240 else text[:237].rstrip() + "..."
    encoded = json.dumps(value, ensure_ascii=False, sort_keys=True)
    return encoded if len(encoded) <= 240 else encoded[:237].rstrip() + "..."


def _snapshot_lessons(snap: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    raw = snap.get("lessons")
    if isinstance(raw, Mapping):
        return {str(k): dict(v) for k, v in raw.items() if isinstance(v, Mapping)}
    return {}


def _snapshot_assessments(snap: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    raw = snap.get("assessment_items")
    if isinstance(raw, Mapping):
        return {str(k): dict(v) for k, v in raw.items() if isinstance(v, Mapping)}
    return {}


def _item_label(doc: Mapping[str, Any]) -> str:
    raw = str(doc.get("title") or doc.get("stem") or doc.get("type") or "Assessment item").strip()
    return raw[:120] if raw else "Assessment item"


def _diff_modules(
    before_course: Mapping[str, Any] | None,
    after_course: Mapping[str, Any] | None,
) -> list[dict[str, Any]]:
    before_mods = {
        str(m["id"]): m for m in (before_course or {}).get("modules", []) if isinstance(m, Mapping)
    }
    after_mods = {
        str(m["id"]): m for m in (after_course or {}).get("modules", []) if isinstance(m, Mapping)
    }
    changes: list[dict[str, Any]] = []
    for mid, m in after_mods.items():
        if mid not in before_mods:
            changes.append(
                {
                    "module_id": mid,
                    "title": str(m.get("title") or mid),
                    "change": "added",
                    "detail": f"Added module ({len(m.get('lessons', []))} lesson(s)).",
                }
            )
            continue
        prev = before_mods[mid]
        diffs: list[str] = []
        if prev.get("title") != m.get("title"):
            diffs.append("title")
        if prev.get("order") != m.get("order"):
            diffs.append(f"order {prev.get('order')} -> {m.get('order')}")
        if prev.get("summary") != m.get("summary"):
            diffs.append("summary")
        if prev.get("lessons") != m.get("lessons"):
            diffs.append("lessons")
        if diffs:
            changes.append(
                {
                    "module_id": mid,
                    "title": str(m.get("title") or mid),
                    "change": "modified",
                    "detail": "Changed: " + ", ".join(diffs),
                }
            )
    for mid, prev in before_mods.items():
        if mid not in after_mods:
            changes.append(
                {
                    "module_id": mid,
                    "title": str(prev.get("title") or mid),
                    "change": "removed",
                    "detail": "Removed module.",
                }
            )
    return changes


def compare_snapshots(
    *,
    course_id: str,
    from_version: int,
    to_version: int,
    from_snap: Mapping[str, Any],
    to_snap: Mapping[str, Any],
) -> dict[str, Any]:
    """Compute a structured `CourseVersionDiff` between two stored snapshots."""
    before_course = (
        from_snap.get("course") if isinstance(from_snap.get("course"), Mapping) else None
    )
    after_course = to_snap.get("course") if isinstance(to_snap.get("course"), Mapping) else None
    before_frame = (
        before_course.get("frame")
        if before_course and isinstance(before_course.get("frame"), Mapping)
        else {}
    )
    after_frame = (
        after_course.get("frame")
        if after_course and isinstance(after_course.get("frame"), Mapping)
        else {}
    )

    frame_keys = sorted(set(before_frame.keys()) | set(after_frame.keys()))
    frame_changes: list[dict[str, Any]] = []
    for key in frame_keys:
        if before_frame.get(key) != after_frame.get(key):
            frame_changes.append(
                {
                    "field": key,
                    "before": _display_value(before_frame.get(key)),
                    "after": _display_value(after_frame.get(key)),
                }
            )

    module_changes = _diff_modules(before_course, after_course)

    before_lessons = _snapshot_lessons(from_snap)
    after_lessons = _snapshot_lessons(to_snap)
    lesson_changes: list[dict[str, Any]] = []
    for lid, after_doc in after_lessons.items():
        if lid not in before_lessons:
            lesson_changes.append(
                {
                    "lesson_id": lid,
                    "title": str(after_doc.get("title") or lid),
                    "change": "added",
                    "changed_fields": ["all"],
                }
            )
            continue
        before_doc = before_lessons[lid]
        changed = [
            key
            for key in sorted(set(before_doc.keys()) | set(after_doc.keys()))
            if key != "meta" and before_doc.get(key) != after_doc.get(key)
        ]
        if changed:
            lesson_changes.append(
                {
                    "lesson_id": lid,
                    "title": str(after_doc.get("title") or lid),
                    "change": "modified",
                    "changed_fields": changed,
                }
            )
    for lid, before_doc in before_lessons.items():
        if lid not in after_lessons:
            lesson_changes.append(
                {
                    "lesson_id": lid,
                    "title": str(before_doc.get("title") or lid),
                    "change": "removed",
                    "changed_fields": ["all"],
                }
            )

    before_items = _snapshot_assessments(from_snap)
    after_items = _snapshot_assessments(to_snap)
    assessment_changes: list[dict[str, Any]] = []
    for iid, after_item in after_items.items():
        if iid not in before_items:
            assessment_changes.append(
                {
                    "item_id": iid,
                    "label": _item_label(after_item),
                    "change": "added",
                    "detail": f"Added {after_item.get('type', 'item')}.",
                }
            )
            continue
        before_item = before_items[iid]
        changed = [
            key
            for key in sorted(set(before_item.keys()) | set(after_item.keys()))
            if key != "meta" and before_item.get(key) != after_item.get(key)
        ]
        if changed:
            assessment_changes.append(
                {
                    "item_id": iid,
                    "label": _item_label(after_item),
                    "change": "modified",
                    "detail": "Changed: " + ", ".join(changed),
                }
            )
    for iid, before_item in before_items.items():
        if iid not in after_items:
            assessment_changes.append(
                {
                    "item_id": iid,
                    "label": _item_label(before_item),
                    "change": "removed",
                    "detail": "Removed item.",
                }
            )

    parts = []
    if frame_changes:
        parts.append(f"{len(frame_changes)} frame field(s)")
    if module_changes:
        parts.append(f"{len(module_changes)} module change(s)")
    if lesson_changes:
        parts.append(f"{len(lesson_changes)} lesson change(s)")
    if assessment_changes:
        parts.append(f"{len(assessment_changes)} assessment change(s)")
    summary = ", ".join(parts) if parts else "No content differences between versions."
    return {
        "course_id": course_id,
        "from_version": from_version,
        "to_version": to_version,
        "summary": summary[:400],
        "frame_changes": frame_changes,
        "module_changes": module_changes,
        "lesson_changes": lesson_changes,
        "assessment_changes": assessment_changes,
    }


def compare_course_versions(
    session: Session,
    *,
    course_id: str,
    from_version: int,
    to_version: int,
) -> dict[str, Any]:
    """Load two version snapshots and return their structured diff."""
    rows = session.scalars(
        select(CourseVersionRow).where(
            CourseVersionRow.course_id == course_id,
            CourseVersionRow.version.in_([from_version, to_version]),
        )
    ).all()
    by_ver = {int(row.version): row.snapshot for row in rows}
    if from_version not in by_ver:
        raise VersionNotFoundError(f"Course {course_id} version {from_version} not found")
    if to_version not in by_ver:
        raise VersionNotFoundError(f"Course {course_id} version {to_version} not found")
    return compare_snapshots(
        course_id=course_id,
        from_version=from_version,
        to_version=to_version,
        from_snap=by_ver[from_version],
        to_snap=by_ver[to_version],
    )
