"""Courses, runs orchestration, output materialization, and local inline runner (Phase 3)."""

from __future__ import annotations

import heapq
import itertools
import logging
import re
import threading
from collections.abc import Callable, Mapping, Sequence
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Literal, cast

from fastapi import Request
from sqlalchemy import delete, desc, select
from sqlalchemy.orm import Session, sessionmaker

from onebe_api.agents import (
    InvalidClaimSourceError,
    build_full_steps,
    build_plan_steps,
    evaluate_qa_report,
    install_fake_responders,
    verify_claims,
)
from onebe_api.audit import build_entry
from onebe_api.config import ModelApiStyle, Settings
from onebe_api.engine import (
    CourseNotFoundError as EngineCourseNotFoundError,
)
from onebe_api.engine import (
    InlineDispatcher,
    RegenerationSourceError,
    RunConflictError,
    RunKind,
    RunNotFoundError,
    RunStateError,
    RunStatus,
    RunView,
    StepStatus,
    WorkflowEngine,
)
from onebe_api.engine import (
    get_run as engine_get_run,
)
from onebe_api.engine import (
    list_runs as engine_list_runs,
)
from onebe_api.engine.types import ACTIVE_RUN_STATUSES
from onebe_api.game_packs import GamePack, GamePackRegistry
from onebe_api.llm import (
    FakeModelClient,
    ModelClient,
    ModelConfigurationError,
    ModelResult,
    build_model_client,
)
from onebe_api.models import (
    AssessmentItemRow,
    CourseRow,
    CourseVersionRow,
    ExportJobRow,
    LessonRow,
    RunRow,
    RunStepRow,
    new_id,
    utcnow,
)
from onebe_api.schemas import ContractValidationError, validate_document
from onebe_api.security import User
from onebe_api.versioning import (
    build_course_snapshot,
    compare_course_versions,
    list_version_summaries,
    record_course_version,
)

logger = logging.getLogger(__name__)

# ADR 0009 Cloud Run L4 server cost benchmark: $1.05 / hour = $0.000291667 / GPU-second.
L4_USD_PER_GPU_SECOND = 1.05 / 3600.0


class CourseError(Exception):
    """Base domain error for the courses and runs service."""


class CourseNotFoundError(CourseError, LookupError):
    """Raised when the requested course does not exist."""


class CourseStateError(CourseError):
    """Raised when an operation conflicts with the course's current state (409)."""


class CourseValidationError(CourseError):
    """Raised when input or plan payload fails schema or domain validation (400)."""

    def __init__(self, message: str, errors: list[dict[str, str]] | None = None) -> None:
        super().__init__(message)
        self.errors = errors or []


class InvalidCursorError(CourseError):
    """Raised when a pagination cursor does not reference a known course (400)."""


class PlanNotFoundError(CourseError, LookupError):
    """Raised when a course has no generated or saved plan yet."""


class LessonNotFoundError(CourseError, LookupError):
    """Raised when the requested lesson does not exist on the course."""


class QaReportNotFoundError(CourseError, LookupError):
    """Raised when a course has no QA report yet."""


class AssessmentItemNotFoundError(CourseError, LookupError):
    """Raised when an assessment item does not exist on the target course."""


class ExportNotFoundError(CourseError, LookupError):
    """Raised when an export job does not exist."""


class ModuleNotFoundError(CourseError, LookupError):
    """Raised when a module does not exist on the target course."""


_ID_RE = re.compile(r"^[a-z]{2,5}_[0-9A-HJKMNP-TV-Z]{26}$")
_REGEN_REQUIRED_KEYS = frozenset({"target_kind", "target_id"})
_REGEN_ALLOWED_KEYS = _REGEN_REQUIRED_KEYS | {"instructions"}
_REGEN_KINDS = frozenset({"course", "module", "lesson", "assessment_item", "scene"})


_COURSE_EDIT_KEYS = frozenset({"base_version", "frame", "modules"})
_LESSON_EDIT_REQUIRED = frozenset(
    {
        "base_version",
        "title",
        "objective_ids",
        "explanation",
        "examples",
        "tactical_breakdowns",
        "drills",
        "training_routines",
        "scenarios",
        "claims",
    }
)
_LESSON_EDIT_ALLOWED = _LESSON_EDIT_REQUIRED | {"estimated_minutes"}
_ITEM_SERVER_OWNED = frozenset({"id", "course_id", "meta"})
_REVIEW_ALLOWED = frozenset({"decision", "comment", "lesson_comments"})


class _UnconfiguredModelClient:
    """Placeholder ModelClient when deployed without ONEBE_MODEL_BASE_URL / ONEBE_MODEL_ID."""

    model_id: str = "unconfigured"

    def generate_json(
        self,
        *,
        system: str,
        user: str,
        schema: dict[str, Any],
        schema_name: str,
        max_tokens: int = 2048,
        temperature: float = 0.2,
    ) -> ModelResult:
        del system, user, schema, schema_name, max_tokens, temperature
        msg = "ONEBE_MODEL_BASE_URL and ONEBE_MODEL_ID must be configured in deployed environments"
        raise ModelConfigurationError(msg)


def build_process_model_client(settings: Settings, game_packs: GamePackRegistry) -> ModelClient:
    """Build the single shared ModelClient for this API or worker process (E06-S03)."""
    if settings.model_api_style is ModelApiStyle.FAKE or (
        not settings.is_deployed and not settings.model_endpoint_configured
    ):
        return install_fake_responders(FakeModelClient(), game_packs)
    if settings.model_endpoint_configured:
        return build_model_client(settings)
    return _UnconfiguredModelClient()


class ThreadSafeInlineDispatcher:
    """Mutex-guarded in-process dispatcher safe across HTTP requests and the runner thread."""

    def __init__(self, clock: Callable[[], datetime] = utcnow) -> None:
        self._clock = clock
        self._lock = threading.RLock()
        self._queue: list[tuple[datetime, int, int]] = []
        self._counter = itertools.count()
        self.enqueued: list[int] = []

    def enqueue(
        self, session: Session, step_ids: Sequence[int], *, delay_seconds: float = 0.0
    ) -> None:
        del session
        due = self._clock() + timedelta(seconds=delay_seconds)
        with self._lock:
            for step_id in step_ids:
                heapq.heappush(self._queue, (due, next(self._counter), step_id))
                self.enqueued.append(step_id)

    def pop_due(self) -> int | None:
        now = self._clock()
        with self._lock:
            if self._queue and self._queue[0][0] <= now:
                _, _, step_id = heapq.heappop(self._queue)
                return step_id
        return None

    def next_due(self) -> datetime | None:
        with self._lock:
            return self._queue[0][0] if self._queue else None


class InlineRunRunner:
    """Single-worker background thread executing inline workflow runs cleanly."""

    def __init__(
        self,
        *,
        session_factory: sessionmaker[Session],
        engine: WorkflowEngine,
        dispatcher: ThreadSafeInlineDispatcher | InlineDispatcher,
        on_run_settled: Callable[[str], None],
    ) -> None:
        self._factory = session_factory
        self._engine = engine
        self._dispatcher = dispatcher
        self._on_run_settled = on_run_settled
        self._cond = threading.Condition()
        self._active_runs: set[str] = set()
        self._stopped = False
        self._thread: threading.Thread | None = None

    def schedule(self, run_id: str) -> None:
        with self._cond:
            if self._stopped:
                return
            self._active_runs.add(run_id)
            if self._thread is None or not self._thread.is_alive():
                self._thread = threading.Thread(
                    target=self._worker_loop, name="onebe-inline-runner", daemon=True
                )
                self._thread.start()
            self._cond.notify_all()

    def wait_idle(self, timeout: float = 30.0) -> bool:
        with self._cond:
            return self._cond.wait_for(
                lambda: self._stopped or not self._active_runs,
                timeout=timeout,
            )

    def shutdown(self, timeout: float = 10.0) -> None:
        with self._cond:
            self._stopped = True
            self._cond.notify_all()
            thread = self._thread
        if thread is not None and thread.is_alive():
            thread.join(timeout=timeout)

    def _pop_due_step(self) -> int | None:
        if isinstance(self._dispatcher, ThreadSafeInlineDispatcher):
            return self._dispatcher.pop_due()
        # Compatibility fallback for callers supplying a stock InlineDispatcher.
        with self._cond:
            due = self._dispatcher.next_due()
            if due is not None and due <= utcnow():
                popped: list[int] = []
                self._dispatcher.drain(popped.append, max_jobs=1)
                return popped[0] if popped else None
            return None

    def _settle_finished_runs(self) -> None:
        with self._cond:
            candidates = list(self._active_runs)
        if not candidates:
            return
        try:
            with self._factory() as session:
                rows = session.execute(
                    select(RunRow.id, RunRow.status).where(RunRow.id.in_(candidates))
                ).all()
        except Exception:
            logger.exception("failed to poll active inline run status")
            return
        terminal = {
            row_id
            for row_id, status_val in rows
            if status_val
            in {
                RunStatus.SUCCEEDED.value,
                RunStatus.FAILED.value,
                RunStatus.CANCELLED.value,
            }
        }
        missing = set(candidates) - {row_id for row_id, _ in rows}
        for run_id in sorted(terminal):
            try:
                self._on_run_settled(run_id)
            except Exception:
                logger.exception("failed to materialize outputs for run %s", run_id)
        with self._cond:
            self._active_runs.difference_update(terminal | missing)
            self._cond.notify_all()

    def _worker_loop(self) -> None:
        while True:
            try:
                with self._cond:
                    while (
                        not self._stopped
                        and not self._active_runs
                        and self._dispatcher.next_due() is None
                    ):
                        self._cond.wait(timeout=0.5)
                    if self._stopped:
                        return

                while True:
                    with self._cond:
                        if self._stopped:
                            return
                    step_id = self._pop_due_step()
                    if step_id is None:
                        break
                    try:
                        self._engine.executor.execute(step_id)
                    except Exception:
                        logger.exception("inline execution failed for step %s", step_id)
                    self._settle_finished_runs()

                self._settle_finished_runs()

                next_due = self._dispatcher.next_due()
                with self._cond:
                    if self._stopped:
                        return
                    if not self._active_runs and next_due is None:
                        continue
                    if next_due is None:
                        self._cond.wait(timeout=0.05)
                    else:
                        delay = (next_due - utcnow()).total_seconds()
                        if delay > 0:
                            self._cond.wait(timeout=min(delay + 0.02, 0.5))
            except Exception:
                logger.exception("inline runner loop iteration failed; retrying")
                with self._cond:
                    if self._stopped:
                        return
                    self._cond.wait(timeout=0.2)


def _iso_utc(dt: datetime) -> str:
    aware = dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)
    return aware.astimezone(UTC).isoformat().replace("+00:00", "Z")


def _course_summary(row: CourseRow) -> dict[str, Any]:
    return {
        "id": row.id,
        "title": row.title,
        "topic": row.topic,
        "game": row.game,
        "game_patch_version": row.game_patch_version,
        "status": row.status,
        "updated_at": _iso_utc(row.updated_at),
    }


def _format_run(view: RunView) -> dict[str, Any]:
    payload = view.to_contract()
    payload["created_at"] = _iso_utc(view.created_at)
    telemetry = dict(payload.get("telemetry") or {})
    gpu_seconds = float(telemetry.get("gpu_seconds", 0.0))
    telemetry["estimated_cost_usd"] = round(gpu_seconds * L4_USD_PER_GPU_SECOND, 6)
    payload["telemetry"] = telemetry
    return payload


def _contract_problem_errors(exc: ContractValidationError) -> list[dict[str, str]]:
    items: list[dict[str, str]] = []
    for item in exc.errors:
        path, _, message = item.partition(": ")
        items.append({"path": path if message else "", "message": message or path})
    return items


class CourseService:
    """Coordinates course persistence, schema validation, workflow runs, and materialization."""

    def __init__(
        self,
        *,
        session_factory: sessionmaker[Session],
        engine: WorkflowEngine,
        game_packs: GamePackRegistry,
        schemas_dir: Path,
        runner: InlineRunRunner | None = None,
    ) -> None:
        self._factory = session_factory
        self._engine = engine
        self._game_packs = game_packs
        self._schemas_dir = schemas_dir
        self._runner = runner

    def _validate(self, schema_name: str, document: dict[str, Any]) -> None:
        try:
            validate_document(schema_name, document, schemas_dir=self._schemas_dir)
        except ContractValidationError as exc:
            raise CourseValidationError(str(exc), _contract_problem_errors(exc)) from exc

    def _require_enabled_pack(self, game_id: str) -> GamePack:
        pack = self._game_packs.get(game_id, include_disabled=False)
        if pack is None:
            raise CourseValidationError(
                f"Game pack '{game_id}' is unknown or disabled",
                [{"path": "game", "message": f"Unknown or disabled game pack: {game_id}"}],
            )
        return pack

    def _sync_finished_runs(self, course_id: str) -> None:
        """Idempotently materialize any terminal runs not yet synced to course rows."""
        with self._factory() as session:
            course_status = session.execute(
                select(CourseRow.status).where(CourseRow.id == course_id)
            ).scalar_one_or_none()
            if course_status is None:
                return
            runs = session.execute(
                select(RunRow.id, RunRow.kind, RunRow.status)
                .where(RunRow.course_id == course_id)
                .order_by(RunRow.created_at, RunRow.id)
            ).all()
            if not runs:
                return
            existing_markers = set(
                session.scalars(
                    select(CourseVersionRow.reason).where(
                        CourseVersionRow.course_id == course_id,
                        CourseVersionRow.reason.like("run:%"),
                    )
                ).all()
            )
        latest_run_id = runs[-1][0]
        pending_ids = [
            run_id
            for run_id, kind_val, status_val in runs
            if (
                status_val == RunStatus.SUCCEEDED.value
                and f"run:{run_id}:{kind_val}" not in existing_markers
            )
            or (
                status_val == RunStatus.FAILED.value
                and course_status in {"planning", "generating"}
                and run_id == latest_run_id
            )
        ]
        for run_id in pending_ids:
            self.materialize_run_outputs(run_id)

    def materialize_run_outputs(self, run_id: str) -> None:
        """Persist completed workflow outputs (plan or full course + lessons + items + QA)."""
        now = utcnow()
        with self._factory() as session:
            course_id = session.execute(
                select(RunRow.course_id).where(RunRow.id == run_id)
            ).scalar_one_or_none()
            if course_id is None:
                return
            course = session.execute(
                select(CourseRow).where(CourseRow.id == course_id).with_for_update()
            ).scalar_one_or_none()
            if course is None:
                return
            run = session.execute(
                select(RunRow).where(RunRow.id == run_id).execution_options(populate_existing=True)
            ).scalar_one_or_none()
            if run is None or run.status not in {RunStatus.SUCCEEDED.value, RunStatus.FAILED.value}:
                return

            if run.status == RunStatus.FAILED.value:
                latest_run_id = session.execute(
                    select(RunRow.id)
                    .where(RunRow.course_id == course.id)
                    .order_by(desc(RunRow.created_at), desc(RunRow.id))
                    .limit(1)
                ).scalar_one_or_none()
                if latest_run_id == run.id and course.status in {"planning", "generating"}:
                    if run.kind == RunKind.REGENERATION.value and course.course_doc is not None:
                        course.status = str(course.course_doc.get("status", "in_review"))
                    else:
                        course.status = "failed"
                    course.updated_at = now
                    session.commit()
                return

            marker = f"run:{run.id}:{run.kind}"
            already_done = session.execute(
                select(CourseVersionRow.id).where(
                    CourseVersionRow.course_id == course.id,
                    CourseVersionRow.reason == marker,
                )
            ).first()
            if already_done is not None:
                return

            steps = (
                session.execute(
                    select(RunStepRow)
                    .where(RunStepRow.run_id == run.id)
                    .order_by(RunStepRow.order_index, RunStepRow.id)
                )
                .scalars()
                .all()
            )
            by_key = {step.step_key: step for step in steps}

            if run.kind == RunKind.PLAN.value:
                plan_step = by_key.get("plan")
                if plan_step is None or not isinstance(plan_step.output_doc, dict):
                    return
                course.plan_doc = deepcopy(plan_step.output_doc)
                if course.status in {"draft", "planning", "failed"}:
                    course.status = "draft"
                course.version += 1
                course.updated_at = now
                if course.course_doc is not None:
                    course.course_doc = {**course.course_doc, "plan": deepcopy(course.plan_doc)}
                session.add(
                    CourseVersionRow(
                        course_id=course.id,
                        version=course.version,
                        snapshot={"plan": course.plan_doc, "status": course.status},
                        actor_id=run.started_by,
                        reason=marker,
                        created_at=now,
                    )
                )
                session.commit()
                return

            if run.kind == RunKind.REGENERATION.value:
                self._materialize_regeneration(
                    session,
                    course=course,
                    run=run,
                    steps=steps,
                    by_key=by_key,
                    marker=marker,
                    now=now,
                )
                session.commit()
                return

            if run.kind == RunKind.FULL.value:
                curr_step = by_key.get("curriculum")
                qa_step = by_key.get("qa")
                if (
                    curr_step is None
                    or not isinstance(curr_step.output_doc, dict)
                    or qa_step is None
                    or not isinstance(qa_step.output_doc, dict)
                ):
                    return

                course_doc = deepcopy(curr_step.output_doc)
                qa_doc = deepcopy(qa_step.output_doc)
                course.version += 1
                course.updated_at = now
                course.status = "in_review"
                course.title = str(course_doc["frame"]["title"])

                course_doc["status"] = "in_review"
                course_doc["game_patch_version"] = course.game_patch_version
                if course.plan_doc is not None:
                    course_doc["plan"] = deepcopy(course.plan_doc)
                meta = dict(course_doc.get("meta") or {})
                meta["version"] = course.version
                meta["run_id"] = run.id
                course_doc["meta"] = meta
                qa_doc["course_version"] = course.version

                course.course_doc = course_doc
                course.qa_report_doc = qa_doc

                # Replace materialized child entities atomically within the same transaction.
                session.execute(delete(LessonRow).where(LessonRow.course_id == course.id))
                session.execute(
                    delete(AssessmentItemRow).where(AssessmentItemRow.course_id == course.id)
                )
                session.flush()

                lesson_docs: list[dict[str, Any]] = []
                for m_idx, mod in enumerate(course_doc.get("modules", [])):
                    mod_id = str(mod["id"])
                    for l_idx, les_entry in enumerate(mod.get("lessons", [])):
                        les_id = str(les_entry["id"])
                        les_step = by_key.get(f"lesson:{les_id}:content")
                        if les_step is None or not isinstance(les_step.output_doc, dict):
                            continue
                        les_doc = deepcopy(les_step.output_doc)
                        les_meta = dict(les_doc.get("meta") or {})
                        les_meta["version"] = course.version
                        les_doc["meta"] = les_meta
                        lesson_docs.append(les_doc)
                        session.add(
                            LessonRow(
                                id=les_id,
                                course_id=course.id,
                                module_id=mod_id,
                                order_index=m_idx * 100 + l_idx,
                                version=course.version,
                                doc=les_doc,
                                updated_at=now,
                            )
                        )

                assessment_steps = [
                    step
                    for step in steps
                    if step.step_key.startswith("assessment:") and isinstance(step.output_doc, dict)
                ]
                item_docs: list[dict[str, Any]] = []
                for a_idx, step in enumerate(assessment_steps):
                    if step.output_doc is None:
                        continue
                    item_doc = deepcopy(step.output_doc)
                    item_meta = dict(item_doc.get("meta") or {})
                    item_meta["version"] = course.version
                    item_doc["meta"] = item_meta
                    item_docs.append(item_doc)
                    session.add(
                        AssessmentItemRow(
                            id=str(item_doc["id"]),
                            course_id=course.id,
                            module_id=str(item_doc["module_id"]),
                            lesson_id=str(item_doc["lesson_id"])
                            if item_doc.get("lesson_id")
                            else None,
                            order_index=a_idx,
                            version=course.version,
                            doc=item_doc,
                            updated_at=now,
                        )
                    )

                session.add(
                    CourseVersionRow(
                        course_id=course.id,
                        version=course.version,
                        snapshot=build_course_snapshot(
                            course_doc=course_doc,
                            lessons={str(doc["id"]): doc for doc in lesson_docs},
                            assessment_items={str(doc["id"]): doc for doc in item_docs},
                            qa_report=qa_doc,
                            status=course.status,
                        ),
                        actor_id=run.started_by,
                        reason=marker,
                        created_at=now,
                    )
                )
                session.commit()

    def _materialize_regeneration(
        self,
        session: Session,
        *,
        course: CourseRow,
        run: RunRow,
        steps: Sequence[RunStepRow],
        by_key: Mapping[str, RunStepRow],
        marker: str,
        now: datetime,
    ) -> None:
        if course.course_doc is None:
            return
        prev_doc_status = str(course.course_doc.get("status", "in_review"))
        review_override: dict[str, Any] | None = None
        if prev_doc_status == "changes_requested":
            next_status = "changes_requested"
        elif prev_doc_status == "approved":
            next_status = "in_review"
            prev_round = int(((course.qa_report_doc or {}).get("review") or {}).get("round", 0))
            review_override = {"status": "pending"}
            if prev_round >= 1:
                review_override["round"] = prev_round
        else:
            next_status = "in_review"

        course.version += 1
        course.updated_at = now
        course.status = next_status
        course_doc = deepcopy(course.course_doc)
        target_kind = run.target_kind
        target_id = run.target_id or ""

        if target_kind == "lesson":
            les_step = by_key.get(f"lesson:{target_id}:content")
            les_row = session.execute(
                select(LessonRow)
                .where(LessonRow.course_id == course.id, LessonRow.id == target_id)
                .with_for_update()
            ).scalar_one_or_none()
            if (
                les_step is not None
                and isinstance(les_step.output_doc, dict)
                and les_row is not None
            ):
                les_doc = self._apply_refined_lesson_row(
                    les_row, output_doc=les_step.output_doc, run_id=run.id, now=now
                )
                self._sync_course_doc_lesson_summary(course_doc, target_id, les_doc)
        elif target_kind == "assessment_item":
            item_step = by_key.get(f"assessment:{target_id}")
            item_row = session.execute(
                select(AssessmentItemRow)
                .where(
                    AssessmentItemRow.course_id == course.id,
                    AssessmentItemRow.id == target_id,
                )
                .with_for_update()
            ).scalar_one_or_none()
            if (
                item_step is not None
                and isinstance(item_step.output_doc, dict)
                and item_row is not None
            ):
                self._apply_refined_item_row(
                    item_row, output_doc=item_step.output_doc, run_id=run.id, now=now
                )
        elif target_kind == "module":
            for key in run.target_step_keys or ():
                step = by_key.get(key)
                if step is None or not isinstance(step.output_doc, dict):
                    continue
                if key.startswith("lesson:") and key.endswith(":content"):
                    les_id = key[len("lesson:") : -len(":content")]
                    les_row = session.execute(
                        select(LessonRow)
                        .where(LessonRow.course_id == course.id, LessonRow.id == les_id)
                        .with_for_update()
                    ).scalar_one_or_none()
                    if les_row is not None:
                        les_doc = self._apply_refined_lesson_row(
                            les_row, output_doc=step.output_doc, run_id=run.id, now=now
                        )
                        self._sync_course_doc_lesson_summary(course_doc, les_id, les_doc)
                elif key.startswith("assessment:"):
                    itm_id = key[len("assessment:") :]
                    item_row = session.execute(
                        select(AssessmentItemRow)
                        .where(
                            AssessmentItemRow.course_id == course.id,
                            AssessmentItemRow.id == itm_id,
                        )
                        .with_for_update()
                    ).scalar_one_or_none()
                    if item_row is not None:
                        self._apply_refined_item_row(
                            item_row, output_doc=step.output_doc, run_id=run.id, now=now
                        )
        elif target_kind == "course":
            curr_step = by_key.get("curriculum")
            if curr_step is not None and isinstance(curr_step.output_doc, dict):
                course_doc = deepcopy(curr_step.output_doc)
                course_doc["game_patch_version"] = course.game_patch_version
                if course.plan_doc is not None:
                    course_doc["plan"] = deepcopy(course.plan_doc)
            existing_lessons = {
                row.id: row
                for row in session.scalars(
                    select(LessonRow).where(LessonRow.course_id == course.id)
                ).all()
            }
            for m_idx, mod in enumerate(course_doc.get("modules", [])):
                mod_id = str(mod["id"])
                for l_idx, les_entry in enumerate(mod.get("lessons", [])):
                    les_id = str(les_entry["id"])
                    les_step = by_key.get(f"lesson:{les_id}:content")
                    if (
                        les_step is None
                        or les_step.status != StepStatus.SUCCEEDED.value
                        or not isinstance(les_step.output_doc, dict)
                    ):
                        continue
                    les_row = existing_lessons.get(les_id)
                    if les_row is not None:
                        self._apply_refined_lesson_row(
                            les_row, output_doc=les_step.output_doc, run_id=run.id, now=now
                        )
                    else:
                        new_les_doc = deepcopy(les_step.output_doc)
                        les_meta = dict(new_les_doc.get("meta") or {})
                        les_meta["version"] = 1
                        les_meta["run_id"] = run.id
                        new_les_doc["meta"] = les_meta
                        session.add(
                            LessonRow(
                                id=les_id,
                                course_id=course.id,
                                module_id=mod_id,
                                order_index=m_idx * 100 + l_idx,
                                version=1,
                                doc=new_les_doc,
                                updated_at=now,
                            )
                        )
            existing_items = {
                row.id: row
                for row in session.scalars(
                    select(AssessmentItemRow).where(AssessmentItemRow.course_id == course.id)
                ).all()
            }
            for step in steps:
                if (
                    not step.step_key.startswith("assessment:")
                    or step.status != StepStatus.SUCCEEDED.value
                    or not isinstance(step.output_doc, dict)
                ):
                    continue
                itm_id = str(step.output_doc["id"])
                item_row = existing_items.get(itm_id)
                if item_row is not None:
                    self._apply_refined_item_row(
                        item_row, output_doc=step.output_doc, run_id=run.id, now=now
                    )

        course_doc["status"] = next_status
        course_meta = dict(course_doc.get("meta") or {})
        course_meta["version"] = course.version
        course_meta["run_id"] = run.id
        course_doc["meta"] = course_meta
        course.title = str(course_doc["frame"]["title"])
        course.course_doc = course_doc
        session.flush()
        self._refresh_qa_and_snapshot(
            session,
            course=course,
            actor_id=run.started_by,
            reason=marker,
            review_override=review_override,
        )

    @staticmethod
    def _apply_refined_lesson_row(
        row: LessonRow, *, output_doc: Mapping[str, Any], run_id: str, now: datetime
    ) -> dict[str, Any]:
        row.version += 1
        les_doc = deepcopy(dict(output_doc))
        les_meta = dict(les_doc.get("meta") or {})
        les_meta["version"] = row.version
        les_meta["run_id"] = run_id
        les_doc["meta"] = les_meta
        row.doc = les_doc
        row.updated_at = now
        return les_doc

    @staticmethod
    def _apply_refined_item_row(
        row: AssessmentItemRow, *, output_doc: Mapping[str, Any], run_id: str, now: datetime
    ) -> dict[str, Any]:
        row.version += 1
        item_doc = deepcopy(dict(output_doc))
        item_meta = dict(item_doc.get("meta") or {})
        item_meta["version"] = row.version
        item_meta["run_id"] = run_id
        item_doc["meta"] = item_meta
        row.doc = item_doc
        row.updated_at = now
        return item_doc

    @staticmethod
    def _sync_course_doc_lesson_summary(
        course_doc: dict[str, Any], lesson_id: str, les_doc: Mapping[str, Any]
    ) -> None:
        for mod in course_doc.get("modules", []):
            for entry in mod.get("lessons", []):
                if entry.get("id") == lesson_id:
                    entry["title"] = str(les_doc["title"])
                    entry["objective_ids"] = list(les_doc["objective_ids"])
                    if "estimated_minutes" in les_doc:
                        entry["estimated_minutes"] = int(les_doc["estimated_minutes"])
                    return

    def list_courses(
        self,
        *,
        limit: int = 25,
        cursor: str | None = None,
    ) -> tuple[list[dict[str, Any]], str | None]:
        with self._factory() as session:
            stmt = select(CourseRow).order_by(desc(CourseRow.updated_at), desc(CourseRow.id))
            if cursor:
                anchor = session.get(CourseRow, cursor)
                if anchor is None:
                    raise InvalidCursorError("Unknown course pagination cursor")
                stmt = stmt.where(
                    (CourseRow.updated_at < anchor.updated_at)
                    | ((CourseRow.updated_at == anchor.updated_at) & (CourseRow.id < anchor.id))
                )
            rows = list(session.scalars(stmt.limit(limit + 1)).all())

        # Materialize finished runs cleanly for returned courses.
        for row in rows[:limit]:
            if row.status in {"planning", "generating"}:
                self._sync_finished_runs(row.id)
        if any(row.status in {"planning", "generating"} for row in rows[:limit]):
            with self._factory() as session:
                ids = [row.id for row in rows[:limit]]
                refreshed = {
                    r.id: r
                    for r in session.scalars(select(CourseRow).where(CourseRow.id.in_(ids))).all()
                }
                rows_page = [refreshed.get(r.id, r) for r in rows[:limit]]
        else:
            rows_page = rows[:limit]

        has_more = len(rows) > limit
        next_cursor = rows_page[-1].id if has_more and rows_page else None
        return [_course_summary(row) for row in rows_page], next_cursor

    def create_course(self, input_doc: dict[str, Any], *, actor: User) -> dict[str, Any]:
        self._validate("course-input", input_doc)
        pack = self._require_enabled_pack(str(input_doc["game"]))
        now = utcnow()
        course = CourseRow(
            id=new_id("crs"),
            game=pack.id,
            game_patch_version=pack.patch_version,
            topic=str(input_doc["topic"]),
            title=None,
            status="draft",
            version=1,
            input_doc=deepcopy(input_doc),
            plan_doc=None,
            course_doc=None,
            qa_report_doc=None,
            created_by=actor.id,
            created_at=now,
            updated_at=now,
        )
        with self._factory() as session:
            session.add(course)
            session.add(
                CourseVersionRow(
                    course_id=course.id,
                    version=1,
                    snapshot={"input": course.input_doc, "status": "draft"},
                    actor_id=actor.id,
                    reason="course.created",
                    created_at=now,
                )
            )
            session.add(
                build_entry(
                    action="course.created",
                    target_kind="course",
                    target_id=course.id,
                    actor_id=actor.id,
                    actor_email=actor.email,
                    details={"game": pack.id, "game_patch_version": pack.patch_version},
                )
            )
            session.commit()
            session.refresh(course)
            return _course_summary(course)

    def get_course(self, course_id: str) -> dict[str, Any]:
        self._sync_finished_runs(course_id)
        with self._factory() as session:
            course = session.get(CourseRow, course_id)
            if course is None:
                raise CourseNotFoundError(course_id)
            if course.course_doc is not None:
                doc = deepcopy(course.course_doc)
                doc["status"] = course.status
                doc["game_patch_version"] = course.game_patch_version
                if course.plan_doc is not None:
                    doc["plan"] = deepcopy(course.plan_doc)
                if isinstance(doc.get("meta"), dict):
                    doc["meta"]["version"] = course.version
                return doc
            draft: dict[str, Any] = {
                "id": course.id,
                "input": deepcopy(course.input_doc),
                "game_patch_version": course.game_patch_version,
                "status": course.status,
            }
            if course.plan_doc is not None:
                draft["plan"] = deepcopy(course.plan_doc)
            return draft

    def get_course_plan(self, course_id: str) -> dict[str, Any]:
        self._sync_finished_runs(course_id)
        with self._factory() as session:
            course = session.get(CourseRow, course_id)
            if course is None:
                raise CourseNotFoundError(course_id)
            if course.plan_doc is None:
                raise PlanNotFoundError(f"Course {course_id} does not have a plan yet")
            return deepcopy(course.plan_doc)

    def update_course_plan(
        self,
        course_id: str,
        plan_doc: dict[str, Any],
        *,
        actor: User,
    ) -> dict[str, Any]:
        self._validate("course-plan", plan_doc)
        self._sync_finished_runs(course_id)
        now = utcnow()
        with self._factory() as session:
            course = session.execute(
                select(CourseRow).where(CourseRow.id == course_id).with_for_update()
            ).scalar_one_or_none()
            if course is None:
                raise CourseNotFoundError(course_id)
            if course.status in {"rejected", "exported"}:
                raise CourseStateError(
                    f"Cannot edit plan for a course with status '{course.status}'"
                )
            active = session.execute(
                select(RunRow.id).where(
                    RunRow.course_id == course_id,
                    RunRow.status.in_([s.value for s in ACTIVE_RUN_STATUSES]),
                )
            ).first()
            if active is not None:
                raise CourseStateError(f"Cannot edit course plan while run {active[0]} is active")
            saved = deepcopy(plan_doc)
            saved["edited_by_designer"] = True
            course.plan_doc = saved
            course.version += 1
            course.updated_at = now
            if course.course_doc is not None:
                course.course_doc = {**course.course_doc, "plan": deepcopy(saved)}
            session.add(
                CourseVersionRow(
                    course_id=course.id,
                    version=course.version,
                    snapshot={"plan": saved, "status": course.status},
                    actor_id=actor.id,
                    reason="plan.updated",
                    created_at=now,
                )
            )
            session.add(
                build_entry(
                    action="course.plan_updated",
                    target_kind="course",
                    target_id=course.id,
                    actor_id=actor.id,
                    actor_email=actor.email,
                    details={
                        "version": course.version,
                        "module_count": saved["module_count"],
                        "lessons_per_module": saved["lessons_per_module"],
                    },
                )
            )
            session.commit()
            return saved

    def start_generation_run(
        self,
        course_id: str,
        *,
        stage: Literal["plan", "full"],
        actor: User,
    ) -> dict[str, Any]:
        self._sync_finished_runs(course_id)
        with self._factory() as session:
            course = session.execute(
                select(CourseRow).where(CourseRow.id == course_id).with_for_update()
            ).scalar_one_or_none()
            if course is None:
                raise CourseNotFoundError(course_id)
            if course.status in {"rejected", "exported"}:
                raise CourseStateError(
                    f"Cannot start generation for a course with status '{course.status}'"
                )
            if stage == "plan":
                steps = build_plan_steps()
                kind = RunKind.PLAN
                next_status = "planning"
            else:
                if course.plan_doc is None:
                    raise CourseStateError(
                        "A course plan must exist before starting full generation"
                    )
                steps = build_full_steps(plan_doc=course.plan_doc, input_doc=course.input_doc)
                kind = RunKind.FULL
                next_status = "generating"
            # Set course status inside the same transaction committed by engine.start_run so an
            # external worker cannot complete before this transaction commits and get clobbered.
            course.status = next_status
            course.updated_at = utcnow()
            try:
                view = self._engine.start_run(
                    session,
                    course_id=course_id,
                    kind=kind,
                    steps=steps,
                    started_by=actor.id,
                )
            except EngineCourseNotFoundError as exc:
                raise CourseNotFoundError(course_id) from exc
            except RunConflictError as exc:
                raise CourseStateError(str(exc)) from exc

        if self._runner is not None:
            self._runner.schedule(view.id)
        return _format_run(view)

    def request_regeneration(
        self, course_id: str, body: dict[str, Any], *, actor: User
    ) -> dict[str, Any]:
        extra = set(body.keys()) - _REGEN_ALLOWED_KEYS
        missing = _REGEN_REQUIRED_KEYS - set(body.keys())
        if extra or missing:
            raise CourseValidationError(
                "Regeneration request must include target_kind and target_id",
                [
                    {
                        "path": "$",
                        "message": (
                            f"Invalid keys; extra={sorted(extra)}, missing={sorted(missing)}"
                        ),
                    }
                ],
            )
        target_kind = body.get("target_kind")
        if not isinstance(target_kind, str) or target_kind not in _REGEN_KINDS:
            raise CourseValidationError(
                f"Invalid target_kind: {target_kind!r}",
                [
                    {
                        "path": "$.target_kind",
                        "message": "Expected course, module, lesson, assessment_item, or scene",
                    }
                ],
            )
        target_id = body.get("target_id")
        if not isinstance(target_id, str) or not _ID_RE.fullmatch(target_id):
            raise CourseValidationError(
                "target_id must match entity ID format",
                [{"path": "$.target_id", "message": "Invalid target_id format"}],
            )
        raw_instructions = body.get("instructions")
        cleaned_instructions: str | None = None
        if raw_instructions is not None:
            if (
                not isinstance(raw_instructions, str)
                or not raw_instructions.strip()
                or len(raw_instructions) > 2000
            ):
                raise CourseValidationError(
                    "instructions must be a non-blank string up to 2000 characters",
                    [{"path": "$.instructions", "message": "Invalid instructions"}],
                )
            cleaned_instructions = raw_instructions.strip()

        self._sync_finished_runs(course_id)
        with self._factory() as session:
            course, existing_course_doc = self._require_editable_course(session, course_id)
            if target_kind == "scene":
                raise CourseStateError(
                    "Scene rendering and scene regeneration belong to Phase 5 visual production."
                )

            target_step_keys, agent_overrides = self._resolve_regeneration_targets(
                session,
                course=course,
                course_doc=existing_course_doc,
                target_kind=target_kind,
                target_id=target_id,
            )
            course.status = "generating"
            course.updated_at = utcnow()
            try:
                view = self._engine.request_regeneration(
                    session,
                    course_id=course_id,
                    target_step_keys=target_step_keys,
                    target_kind=target_kind,
                    target_id=target_id,
                    instructions=cleaned_instructions,
                    started_by=actor.id,
                    agent_overrides=agent_overrides,
                )
            except (RegenerationSourceError, RunConflictError) as exc:
                raise CourseStateError(str(exc)) from exc

        if self._runner is not None:
            self._runner.schedule(view.id)
        return _format_run(view)

    @staticmethod
    def _resolve_regeneration_targets(
        session: Session,
        *,
        course: CourseRow,
        course_doc: dict[str, Any],
        target_kind: str,
        target_id: str,
    ) -> tuple[list[str], dict[str, str]]:
        if target_kind == "course":
            if target_id != course.id:
                raise CourseNotFoundError(target_id)
            return ["curriculum"], {"curriculum": "refinement:course"}

        if target_kind == "lesson":
            lesson_row = session.execute(
                select(LessonRow).where(LessonRow.course_id == course.id, LessonRow.id == target_id)
            ).scalar_one_or_none()
            if lesson_row is None:
                raise LessonNotFoundError(target_id)
            key = f"lesson:{target_id}:content"
            return [key], {key: "refinement:lesson"}

        if target_kind == "assessment_item":
            item_row = session.execute(
                select(AssessmentItemRow).where(
                    AssessmentItemRow.course_id == course.id,
                    AssessmentItemRow.id == target_id,
                )
            ).scalar_one_or_none()
            if item_row is None:
                raise AssessmentItemNotFoundError(target_id)
            key = f"assessment:{target_id}"
            return [key], {key: "refinement:assessment_item"}

        target_mod = next(
            (m for m in course_doc.get("modules", []) if m.get("id") == target_id),
            None,
        )
        if target_mod is None:
            raise ModuleNotFoundError(target_id)
        lesson_keys = [f"lesson:{les['id']}:content" for les in target_mod.get("lessons", [])]
        item_ids = session.scalars(
            select(AssessmentItemRow.id)
            .where(
                AssessmentItemRow.course_id == course.id,
                AssessmentItemRow.module_id == target_id,
            )
            .order_by(AssessmentItemRow.order_index, AssessmentItemRow.id)
        ).all()
        item_keys = [f"assessment:{iid}" for iid in item_ids]

        latest_source_id = session.execute(
            select(RunRow.id)
            .where(
                RunRow.course_id == course.id,
                RunRow.status == RunStatus.SUCCEEDED.value,
                RunRow.kind.in_([RunKind.FULL.value, RunKind.REGENERATION.value]),
            )
            .order_by(desc(RunRow.created_at), desc(RunRow.id))
            .limit(1)
        ).scalar_one_or_none()
        source_keys = (
            set(
                session.scalars(
                    select(RunStepRow.step_key).where(RunStepRow.run_id == latest_source_id)
                ).all()
            )
            if latest_source_id is not None
            else set()
        )
        targets = [k for k in [*lesson_keys, *item_keys] if k in source_keys]
        if not targets:
            raise CourseStateError(
                f"Module {target_id} has no previously generated items to regenerate from"
            )
        overrides = {
            k: ("refinement:lesson" if k.startswith("lesson:") else "refinement:assessment_item")
            for k in targets
        }
        return targets, overrides

    def get_run(self, run_id: str) -> dict[str, Any]:
        with self._factory() as session:
            view = engine_get_run(session, run_id)
            if view is None:
                raise RunNotFoundError(run_id)
        if view.status in {RunStatus.SUCCEEDED, RunStatus.FAILED}:
            self.materialize_run_outputs(run_id)
            with self._factory() as session:
                refreshed = engine_get_run(session, run_id)
                if refreshed is not None:
                    view = refreshed
        return _format_run(view)

    def resume_run(self, run_id: str, *, actor: User) -> dict[str, Any]:
        with self._factory() as session:
            target = session.execute(
                select(RunRow.course_id, RunRow.kind).where(RunRow.id == run_id)
            ).first()
            if target is None:
                raise RunNotFoundError(run_id)
            course_id, kind_val = target
            course = session.execute(
                select(CourseRow).where(CourseRow.id == course_id).with_for_update()
            ).scalar_one_or_none()
            if course is None:
                raise CourseNotFoundError(course_id)
            if course.status in {"rejected", "exported"}:
                raise CourseStateError(
                    f"Cannot resume a run for a course with status '{course.status}'"
                )
            latest_run_id = session.execute(
                select(RunRow.id)
                .where(RunRow.course_id == course_id)
                .order_by(desc(RunRow.created_at), desc(RunRow.id))
                .limit(1)
            ).scalar_one_or_none()
            if latest_run_id is not None and latest_run_id != run_id:
                raise CourseStateError(
                    f"Cannot resume run {run_id}: a newer run ({latest_run_id}) exists"
                )
            course.status = "planning" if kind_val == RunKind.PLAN.value else "generating"
            course.updated_at = utcnow()
            try:
                view = self._engine.resume_run(session, run_id=run_id, requested_by=actor.id)
            except (RunStateError, RunConflictError) as exc:
                raise CourseStateError(str(exc)) from exc

        if self._runner is not None:
            self._runner.schedule(view.id)
        return _format_run(view)

    def list_runs(self, course_id: str) -> list[dict[str, Any]]:
        self._sync_finished_runs(course_id)
        with self._factory() as session:
            course = session.get(CourseRow, course_id)
            if course is None:
                raise CourseNotFoundError(course_id)
            views = engine_list_runs(session, course_id)
        return [_format_run(view) for view in views]

    def get_lesson(self, course_id: str, lesson_id: str) -> dict[str, Any]:
        self._sync_finished_runs(course_id)
        with self._factory() as session:
            course = session.get(CourseRow, course_id)
            if course is None:
                raise CourseNotFoundError(course_id)
            lesson = session.execute(
                select(LessonRow).where(
                    LessonRow.course_id == course_id,
                    LessonRow.id == lesson_id,
                )
            ).scalar_one_or_none()
            if lesson is None:
                raise LessonNotFoundError(lesson_id)
            return deepcopy(lesson.doc)

    def list_assessment_items(self, course_id: str) -> list[dict[str, Any]]:
        self._sync_finished_runs(course_id)
        with self._factory() as session:
            course = session.get(CourseRow, course_id)
            if course is None:
                raise CourseNotFoundError(course_id)
            rows = session.scalars(
                select(AssessmentItemRow)
                .where(AssessmentItemRow.course_id == course_id)
                .order_by(AssessmentItemRow.order_index, AssessmentItemRow.id)
            ).all()
            return [deepcopy(row.doc) for row in rows]

    def get_qa_report(self, course_id: str) -> dict[str, Any]:
        self._sync_finished_runs(course_id)
        with self._factory() as session:
            course = session.get(CourseRow, course_id)
            if course is None:
                raise CourseNotFoundError(course_id)
            if course.qa_report_doc is None:
                raise QaReportNotFoundError(f"Course {course_id} does not have a QA report yet")
            return deepcopy(course.qa_report_doc)

    @staticmethod
    def _require_base_version(body: dict[str, Any]) -> int:
        base_ver = body.get("base_version")
        if not isinstance(base_ver, int) or isinstance(base_ver, bool) or base_ver < 1:
            raise CourseValidationError(
                "base_version must be an integer >= 1",
                [{"path": "$.base_version", "message": "Expected integer >= 1"}],
            )
        return base_ver

    @staticmethod
    def _require_no_active_run(session: Session, course_id: str) -> None:
        active = session.execute(
            select(RunRow.id).where(
                RunRow.course_id == course_id,
                RunRow.status.in_([s.value for s in ACTIVE_RUN_STATUSES]),
            )
        ).first()
        if active is not None:
            raise CourseStateError(f"Cannot modify course while run {active[0]} is active")

    @staticmethod
    def _require_editable_course(
        session: Session, course_id: str
    ) -> tuple[CourseRow, dict[str, Any]]:
        course = session.execute(
            select(CourseRow).where(CourseRow.id == course_id).with_for_update()
        ).scalar_one_or_none()
        if course is None:
            raise CourseNotFoundError(course_id)
        CourseService._require_no_active_run(session, course_id)
        if course.course_doc is None:
            raise CourseStateError("Course has not been generated yet")
        if course.status in {"rejected", "exported"}:
            raise CourseStateError(f"Courses with status '{course.status}' cannot be modified")
        return course, course.course_doc

    @staticmethod
    def _load_child_docs(
        session: Session, course_id: str
    ) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
        lesson_rows = session.scalars(
            select(LessonRow)
            .where(LessonRow.course_id == course_id)
            .order_by(LessonRow.order_index, LessonRow.id)
        ).all()
        item_rows = session.scalars(
            select(AssessmentItemRow)
            .where(AssessmentItemRow.course_id == course_id)
            .order_by(AssessmentItemRow.order_index, AssessmentItemRow.id)
        ).all()
        return (
            {row.id: deepcopy(row.doc) for row in lesson_rows},
            {row.id: deepcopy(row.doc) for row in item_rows},
        )

    def _verify_client_claims(self, raw_claims: Any, pack: GamePack) -> list[dict[str, Any]]:
        if not isinstance(raw_claims, list):
            raise CourseValidationError(
                "claims must be a list",
                [{"path": "$.claims", "message": "Expected array"}],
            )
        for idx, item in enumerate(raw_claims):
            if not isinstance(item, dict):
                raise CourseValidationError(
                    "Each claim must be an object",
                    [{"path": f"$.claims[{idx}]", "message": "Expected object"}],
                )
            extra = set(item.keys()) - {"text", "source_ids"}
            if extra or "text" not in item:
                raise CourseValidationError(
                    "Claims must send only text and optional source_ids",
                    [
                        {
                            "path": f"$.claims[{idx}]",
                            "message": f"Invalid keys: {sorted(extra) or 'missing text'}",
                        }
                    ],
                )
            text = item.get("text")
            if not isinstance(text, str) or not text.strip():
                raise CourseValidationError(
                    "Claim text must not be blank",
                    [{"path": f"$.claims[{idx}].text", "message": "Must be a non-blank string"}],
                )
            source_ids = item.get("source_ids")
            if source_ids is not None and (
                not isinstance(source_ids, list)
                or not all(isinstance(s, str) and s.strip() for s in source_ids)
                or len(set(source_ids)) != len(source_ids)
            ):
                raise CourseValidationError(
                    "source_ids must contain unique non-blank strings",
                    [{"path": f"$.claims[{idx}].source_ids", "message": "Invalid source_ids"}],
                )
        try:
            return verify_claims(
                raw_claims,
                pack=pack,
                registry=self._game_packs,
                reject_unknown_sources=True,
            )
        except InvalidClaimSourceError as exc:
            raise CourseValidationError(
                str(exc),
                [{"path": "$.claims", "message": str(exc)}],
            ) from exc

    def _refresh_qa_and_snapshot(
        self,
        session: Session,
        *,
        course: CourseRow,
        actor_id: str | None,
        reason: str,
        review_override: dict[str, Any] | None = None,
    ) -> None:
        pack = self._game_packs.get(course.game, include_disabled=True)
        if pack is None or course.course_doc is None:
            return
        lessons_map, items_map = self._load_child_docs(session, course.id)
        raw_review = (course.qa_report_doc or {}).get("review")
        existing_review: dict[str, Any] = (
            deepcopy(raw_review) if isinstance(raw_review, dict) else {"status": "pending"}
        )
        review_doc: dict[str, Any] = (
            review_override if review_override is not None else existing_review
        )
        if review_override is None and course.status == "approved":
            # Any content edit after approval invalidates prior approval until re-reviewed (PRD §8).
            course.status = "in_review"
            course.course_doc = {**course.course_doc, "status": "in_review"}
            prev_round = existing_review.get("round")
            review_doc = {"status": "pending"}
            if isinstance(prev_round, int) and prev_round >= 1:
                review_doc["round"] = prev_round
        qa_doc = evaluate_qa_report(
            course_doc=course.course_doc,
            pack=pack,
            lesson_docs=lessons_map,
            assessment_docs=items_map,
            review=review_doc,
        )
        self._validate("qa-report", qa_doc)
        course.qa_report_doc = qa_doc
        record_course_version(
            session,
            course=course,
            actor_id=actor_id,
            reason=reason,
            lessons=lessons_map,
            assessment_items=items_map,
        )

    @staticmethod
    def _starter_lesson_doc(
        *,
        course: CourseRow,
        module_id: str,
        les_entry: dict[str, Any],
        now: datetime,
    ) -> dict[str, Any]:
        return {
            "id": str(les_entry["id"]),
            "course_id": course.id,
            "module_id": module_id,
            "title": str(les_entry["title"]),
            "objective_ids": list(les_entry["objective_ids"]),
            "game_patch_version": course.game_patch_version,
            "estimated_minutes": int(les_entry.get("estimated_minutes", 15)),
            "explanation": (
                f"Lesson outline for {les_entry['title']}. Add detailed coaching notes here."
            ),
            "examples": [
                {
                    "title": f"Worked example: {les_entry['title']}",
                    "body": f"Review a match scenario illustrating {les_entry['title']}.",
                }
            ],
            "tactical_breakdowns": [],
            "drills": [],
            "training_routines": [],
            "scenarios": [],
            "claims": [],
            "meta": {
                "run_id": new_id("run"),
                "version": 1,
                "generated_at": _iso_utc(now),
                "edited_by_human": True,
            },
        }

    @staticmethod
    def _validate_course_cross_refs(course_doc: dict[str, Any]) -> None:
        errors: list[dict[str, str]] = []
        frame = course_doc.get("frame") or {}
        objective_ids = {str(obj["id"]) for obj in frame.get("objectives", [])}
        modules = course_doc.get("modules", [])
        seen_mods: set[str] = set()
        seen_lessons: set[str] = set()
        for m_idx, mod in enumerate(modules):
            mod_id = str(mod["id"])
            if mod_id in seen_mods:
                errors.append(
                    {"path": f"$.modules[{m_idx}].id", "message": f"Duplicate module id: {mod_id}"}
                )
            seen_mods.add(mod_id)
            if mod.get("order") != m_idx + 1:
                errors.append(
                    {
                        "path": f"$.modules[{m_idx}].order",
                        "message": f"Module order must be {m_idx + 1}",
                    }
                )
            for l_idx, les in enumerate(mod.get("lessons", [])):
                les_id = str(les["id"])
                if les_id in seen_lessons:
                    errors.append(
                        {
                            "path": f"$.modules[{m_idx}].lessons[{l_idx}].id",
                            "message": f"Duplicate lesson id: {les_id}",
                        }
                    )
                seen_lessons.add(les_id)
                if les.get("order") != l_idx + 1:
                    errors.append(
                        {
                            "path": f"$.modules[{m_idx}].lessons[{l_idx}].order",
                            "message": f"Lesson order must be {l_idx + 1}",
                        }
                    )
                bad_objs = [oid for oid in les.get("objective_ids", []) if oid not in objective_ids]
                if bad_objs:
                    errors.append(
                        {
                            "path": f"$.modules[{m_idx}].lessons[{l_idx}].objective_ids",
                            "message": f"Unknown objective_id(s): {bad_objs}",
                        }
                    )

        pathway_mods: set[str] = set()
        for p_idx, stage in enumerate(frame.get("pathway", [])):
            for mid in stage.get("module_ids", []):
                if mid not in seen_mods:
                    errors.append(
                        {
                            "path": f"$.frame.pathway[{p_idx}].module_ids",
                            "message": f"Unknown module_id in pathway: {mid}",
                        }
                    )
                pathway_mods.add(str(mid))
        missing_from_pathway = sorted(seen_mods - pathway_mods)
        if missing_from_pathway:
            errors.append(
                {
                    "path": "$.frame.pathway",
                    "message": f"Module(s) missing from pathway: {missing_from_pathway}",
                }
            )
        if errors:
            raise CourseValidationError("Course cross-reference validation failed", errors)

    @staticmethod
    def _validate_assessment_cross_refs(
        item_doc: dict[str, Any],
        *,
        course_doc: dict[str, Any],
        lesson_modules: Mapping[str, str],
    ) -> None:
        errors: list[dict[str, str]] = []
        objective_ids = {str(obj["id"]) for obj in course_doc["frame"].get("objectives", [])}
        bad_objs = [oid for oid in item_doc.get("objective_ids", []) if oid not in objective_ids]
        if bad_objs:
            errors.append(
                {
                    "path": "$.objective_ids",
                    "message": f"Unknown objective_id(s): {bad_objs}",
                }
            )
        lesson_id = item_doc.get("lesson_id")
        if lesson_id is not None:
            les_mod = lesson_modules.get(str(lesson_id))
            if les_mod is None:
                errors.append(
                    {
                        "path": "$.lesson_id",
                        "message": f"Unknown lesson_id: {lesson_id}",
                    }
                )
            elif les_mod != str(item_doc["module_id"]):
                errors.append(
                    {
                        "path": "$.lesson_id",
                        "message": (
                            f"Lesson {lesson_id} belongs to module {les_mod}, "
                            f"not {item_doc['module_id']}"
                        ),
                    }
                )
        options = item_doc.get("options")
        if isinstance(options, list):
            opt_ids = [str(opt["id"]) for opt in options if isinstance(opt, dict) and "id" in opt]
            if len(opt_ids) != len(set(opt_ids)):
                errors.append(
                    {"path": "$.options", "message": "Option ids must be unique within an item"}
                )
        rubric = item_doc.get("rubric")
        if isinstance(rubric, dict):
            raw_levels = [str(lvl["id"]) for lvl in rubric.get("levels", [])]
            if len(raw_levels) != len(set(raw_levels)):
                errors.append(
                    {"path": "$.rubric.levels", "message": "Rubric level ids must be unique"}
                )
            level_set = set(raw_levels)
            for c_idx, crit in enumerate(rubric.get("criteria", [])):
                c_bad = [oid for oid in crit.get("objective_ids", []) if oid not in objective_ids]
                if c_bad:
                    errors.append(
                        {
                            "path": f"$.rubric.criteria[{c_idx}].objective_ids",
                            "message": f"Unknown objective_id(s): {c_bad}",
                        }
                    )
                desc_keys = set((crit.get("descriptors") or {}).keys())
                if desc_keys != level_set:
                    errors.append(
                        {
                            "path": f"$.rubric.criteria[{c_idx}].descriptors",
                            "message": (
                                f"Descriptor keys {sorted(desc_keys)} must match "
                                f"level ids {sorted(level_set)}"
                            ),
                        }
                    )
        if errors:
            raise CourseValidationError("Assessment cross-reference validation failed", errors)

    def update_course(self, course_id: str, body: dict[str, Any], *, actor: User) -> dict[str, Any]:
        extra = set(body.keys()) - _COURSE_EDIT_KEYS
        missing = _COURSE_EDIT_KEYS - set(body.keys())
        if extra or missing:
            raise CourseValidationError(
                "Course edit payload must contain only base_version, frame, and modules",
                [
                    {
                        "path": "$",
                        "message": (
                            f"Invalid keys; extra={sorted(extra)}, missing={sorted(missing)}"
                        ),
                    }
                ],
            )
        base_version = self._require_base_version(body)
        self._sync_finished_runs(course_id)
        now = utcnow()
        with self._factory() as session:
            course, existing_course_doc = self._require_editable_course(session, course_id)
            if course.version != base_version:
                raise CourseStateError(
                    f"Version conflict: course is v{course.version}, "
                    f"edit used base_version {base_version}"
                )
            new_ver = course.version + 1
            candidate = deepcopy(existing_course_doc)
            candidate["frame"] = deepcopy(body["frame"])
            candidate["modules"] = deepcopy(body["modules"])
            if course.status == "approved":
                candidate["status"] = "in_review"
            meta = dict(candidate.get("meta") or {})
            meta["version"] = new_ver
            meta["edited_by_human"] = True
            candidate["meta"] = meta
            self._validate("course", candidate)
            self._validate_course_cross_refs(candidate)

            existing_lessons = {
                row.id: row
                for row in session.scalars(
                    select(LessonRow).where(LessonRow.course_id == course_id)
                ).all()
            }
            kept_lesson_ids: set[str] = set()
            valid_module_ids: set[str] = set()
            lesson_target_module: dict[str, str] = {}
            for m_idx, mod in enumerate(candidate["modules"]):
                mod_id = str(mod["id"])
                valid_module_ids.add(mod_id)
                for l_idx, les_entry in enumerate(mod["lessons"]):
                    les_id = str(les_entry["id"])
                    kept_lesson_ids.add(les_id)
                    lesson_target_module[les_id] = mod_id
                    existing_row = existing_lessons.get(les_id)
                    if existing_row is not None:
                        les_doc = deepcopy(existing_row.doc)
                        changed = (
                            les_doc.get("module_id") != mod_id
                            or les_doc.get("title") != str(les_entry["title"])
                            or les_doc.get("objective_ids") != list(les_entry["objective_ids"])
                            or (
                                "estimated_minutes" in les_entry
                                and les_doc.get("estimated_minutes")
                                != les_entry["estimated_minutes"]
                            )
                        )
                        les_doc["module_id"] = mod_id
                        les_doc["title"] = str(les_entry["title"])
                        les_doc["objective_ids"] = list(les_entry["objective_ids"])
                        if "estimated_minutes" in les_entry:
                            les_doc["estimated_minutes"] = les_entry["estimated_minutes"]
                        if changed:
                            existing_row.version += 1
                            les_meta = dict(les_doc.get("meta") or {})
                            les_meta["version"] = existing_row.version
                            les_doc["meta"] = les_meta
                        self._validate("lesson", les_doc)
                        existing_row.module_id = mod_id
                        existing_row.order_index = m_idx * 100 + l_idx
                        existing_row.doc = les_doc
                        existing_row.updated_at = now
                    else:
                        if session.get(LessonRow, les_id) is not None:
                            raise CourseValidationError(
                                f"Lesson id {les_id} is already in use",
                                [
                                    {
                                        "path": f"$.modules[{m_idx}].lessons[{l_idx}].id",
                                        "message": f"Lesson id {les_id} already exists",
                                    }
                                ],
                            )
                        starter = self._starter_lesson_doc(
                            course=course, module_id=mod_id, les_entry=les_entry, now=now
                        )
                        self._validate("lesson", starter)
                        session.add(
                            LessonRow(
                                id=les_id,
                                course_id=course.id,
                                module_id=mod_id,
                                order_index=m_idx * 100 + l_idx,
                                version=1,
                                doc=starter,
                                updated_at=now,
                            )
                        )

            for les_id, row in existing_lessons.items():
                if les_id not in kept_lesson_ids:
                    session.delete(row)

            # Sync moved lessons' assessment items, drop deleted module items, clear lesson_id.
            for item_row in session.scalars(
                select(AssessmentItemRow).where(AssessmentItemRow.course_id == course_id)
            ).all():
                if item_row.lesson_id and item_row.lesson_id in lesson_target_module:
                    target_mod = lesson_target_module[item_row.lesson_id]
                    if item_row.module_id != target_mod:
                        item_doc = deepcopy(item_row.doc)
                        item_row.version += 1
                        item_row.module_id = target_mod
                        item_doc["module_id"] = target_mod
                        item_meta = dict(item_doc.get("meta") or {})
                        item_meta["version"] = item_row.version
                        item_doc["meta"] = item_meta
                        item_row.doc = item_doc
                        item_row.updated_at = now
                elif item_row.module_id not in valid_module_ids:
                    session.delete(item_row)
                elif item_row.lesson_id and item_row.lesson_id not in kept_lesson_ids:
                    item_doc = deepcopy(item_row.doc)
                    item_doc.pop("lesson_id", None)
                    item_row.version += 1
                    item_row.lesson_id = None
                    item_meta = dict(item_doc.get("meta") or {})
                    item_meta["version"] = item_row.version
                    item_doc["meta"] = item_meta
                    item_row.doc = item_doc
                    item_row.updated_at = now

            course.version = new_ver
            course.title = str(candidate["frame"]["title"])
            course.course_doc = candidate
            course.updated_at = now
            session.flush()
            self._refresh_qa_and_snapshot(
                session, course=course, actor_id=actor.id, reason="course.edited"
            )
            session.add(
                build_entry(
                    action="course.updated",
                    target_kind="course",
                    target_id=course.id,
                    actor_id=actor.id,
                    actor_email=actor.email,
                    details={"version": course.version, "modules": len(candidate["modules"])},
                )
            )
            session.commit()
        return self.get_course(course_id)

    def update_lesson(
        self, course_id: str, lesson_id: str, body: dict[str, Any], *, actor: User
    ) -> dict[str, Any]:
        extra = set(body.keys()) - _LESSON_EDIT_ALLOWED
        missing = _LESSON_EDIT_REQUIRED - set(body.keys())
        if extra or missing:
            raise CourseValidationError(
                "Invalid lesson edit fields",
                [
                    {
                        "path": "$",
                        "message": (
                            f"Invalid keys; extra={sorted(extra)}, missing={sorted(missing)}"
                        ),
                    }
                ],
            )
        base_version = self._require_base_version(body)
        self._sync_finished_runs(course_id)
        now = utcnow()
        with self._factory() as session:
            course, existing_course_doc = self._require_editable_course(session, course_id)
            pack = self._game_packs.get(course.game, include_disabled=True)
            if pack is None:
                raise CourseStateError(f"Game pack '{course.game}' is unavailable")
            lesson_row = session.execute(
                select(LessonRow)
                .where(LessonRow.course_id == course_id, LessonRow.id == lesson_id)
                .with_for_update()
            ).scalar_one_or_none()
            if lesson_row is None:
                raise LessonNotFoundError(lesson_id)
            if lesson_row.version != base_version:
                raise CourseStateError(
                    f"Version conflict: lesson is v{lesson_row.version}, "
                    f"edit used base_version {base_version}"
                )

            verified_claims = self._verify_client_claims(body["claims"], pack)
            new_lesson_ver = lesson_row.version + 1
            candidate = {
                "id": lesson_row.id,
                "course_id": course.id,
                "module_id": lesson_row.module_id,
                "game_patch_version": course.game_patch_version,
                "title": body["title"],
                "objective_ids": deepcopy(body["objective_ids"]),
                "explanation": body["explanation"],
                "examples": deepcopy(body["examples"]),
                "tactical_breakdowns": deepcopy(body["tactical_breakdowns"]),
                "drills": deepcopy(body["drills"]),
                "training_routines": deepcopy(body["training_routines"]),
                "scenarios": deepcopy(body["scenarios"]),
                "claims": verified_claims,
                "meta": {
                    **dict(lesson_row.doc.get("meta") or {}),
                    "version": new_lesson_ver,
                    "edited_by_human": True,
                },
            }
            if "estimated_minutes" in body and body["estimated_minutes"] is not None:
                candidate["estimated_minutes"] = body["estimated_minutes"]
            self._validate("lesson", candidate)
            valid_objs = {str(o["id"]) for o in existing_course_doc["frame"].get("objectives", [])}
            bad_objs = [oid for oid in candidate["objective_ids"] if oid not in valid_objs]
            if bad_objs:
                raise CourseValidationError(
                    f"Unknown objective_id(s): {bad_objs}",
                    [
                        {
                            "path": "$.objective_ids",
                            "message": f"Unknown objective_id(s): {bad_objs}",
                        }
                    ],
                )

            lesson_row.version = new_lesson_ver
            lesson_row.doc = candidate
            lesson_row.updated_at = now

            new_course_ver = course.version + 1
            updated_course_doc = deepcopy(existing_course_doc)
            for mod in updated_course_doc.get("modules", []):
                for les in mod.get("lessons", []):
                    if les.get("id") == lesson_id:
                        les["title"] = candidate["title"]
                        les["objective_ids"] = list(candidate["objective_ids"])
                        if "estimated_minutes" in candidate:
                            les["estimated_minutes"] = candidate["estimated_minutes"]
            updated_course_doc["meta"] = {
                **dict(updated_course_doc.get("meta") or {}),
                "version": new_course_ver,
                "edited_by_human": True,
            }
            self._validate("course", updated_course_doc)
            course.course_doc = updated_course_doc
            course.version = new_course_ver
            course.updated_at = now
            session.flush()
            self._refresh_qa_and_snapshot(
                session, course=course, actor_id=actor.id, reason="lesson.edited"
            )
            session.add(
                build_entry(
                    action="lesson.updated",
                    target_kind="lesson",
                    target_id=lesson_id,
                    actor_id=actor.id,
                    actor_email=actor.email,
                    details={"course_id": course.id, "version": new_lesson_ver},
                )
            )
            session.commit()
            return deepcopy(candidate)

    def create_assessment_item(
        self, course_id: str, body: dict[str, Any], *, actor: User
    ) -> dict[str, Any]:
        forbidden = _ITEM_SERVER_OWNED & set(body.keys())
        if forbidden:
            raise CourseValidationError(
                f"Server-owned fields cannot be sent: {sorted(forbidden)}",
                [{"path": "$", "message": f"Forbidden fields: {sorted(forbidden)}"}],
            )
        self._sync_finished_runs(course_id)
        now = utcnow()
        with self._factory() as session:
            course, existing_course_doc = self._require_editable_course(session, course_id)
            pack = self._game_packs.get(course.game, include_disabled=True)
            if pack is None:
                raise CourseStateError(f"Game pack '{course.game}' is unavailable")
            module_ids = [str(m["id"]) for m in existing_course_doc.get("modules", [])]
            target_module = str(body.get("module_id") or (module_ids[0] if module_ids else ""))
            if target_module not in module_ids:
                raise CourseValidationError(
                    f"Unknown module_id: {target_module}",
                    [{"path": "$.module_id", "message": "Unknown module_id"}],
                )
            candidate = {k: deepcopy(v) for k, v in body.items() if k != "claims"}
            candidate["id"] = new_id("itm")
            candidate["course_id"] = course.id
            candidate["module_id"] = target_module
            candidate["meta"] = {
                "run_id": new_id("run"),
                "version": 1,
                "generated_at": _iso_utc(now),
                "edited_by_human": True,
            }
            if "claims" in body:
                candidate["claims"] = self._verify_client_claims(body["claims"], pack)
            self._validate("assessment-item", candidate)
            lesson_modules = dict(
                session.execute(
                    select(LessonRow.id, LessonRow.module_id).where(
                        LessonRow.course_id == course_id
                    )
                ).all()
            )
            self._validate_assessment_cross_refs(
                candidate, course_doc=existing_course_doc, lesson_modules=lesson_modules
            )

            max_order = (
                session.scalars(
                    select(AssessmentItemRow.order_index)
                    .where(AssessmentItemRow.course_id == course_id)
                    .order_by(desc(AssessmentItemRow.order_index))
                    .limit(1)
                ).first()
                or 0
            )
            session.add(
                AssessmentItemRow(
                    id=candidate["id"],
                    course_id=course.id,
                    module_id=target_module,
                    lesson_id=str(candidate["lesson_id"]) if candidate.get("lesson_id") else None,
                    order_index=int(max_order) + 1,
                    version=1,
                    doc=candidate,
                    updated_at=now,
                )
            )
            course.version += 1
            course.updated_at = now
            session.flush()
            self._refresh_qa_and_snapshot(
                session, course=course, actor_id=actor.id, reason="assessment_item.created"
            )
            session.add(
                build_entry(
                    action="assessment_item.created",
                    target_kind="assessment_item",
                    target_id=candidate["id"],
                    actor_id=actor.id,
                    actor_email=actor.email,
                    details={"course_id": course.id, "type": candidate.get("type")},
                )
            )
            session.commit()
            return deepcopy(candidate)

    def update_assessment_item(
        self, course_id: str, item_id: str, body: dict[str, Any], *, actor: User
    ) -> dict[str, Any]:
        forbidden = _ITEM_SERVER_OWNED & set(body.keys())
        if forbidden:
            raise CourseValidationError(
                f"Server-owned fields cannot be sent: {sorted(forbidden)}",
                [{"path": "$", "message": f"Forbidden fields: {sorted(forbidden)}"}],
            )
        base_version = self._require_base_version(body)
        self._sync_finished_runs(course_id)
        now = utcnow()
        with self._factory() as session:
            course, existing_course_doc = self._require_editable_course(session, course_id)
            pack = self._game_packs.get(course.game, include_disabled=True)
            if pack is None:
                raise CourseStateError(f"Game pack '{course.game}' is unavailable")
            item_row = session.execute(
                select(AssessmentItemRow)
                .where(AssessmentItemRow.course_id == course_id, AssessmentItemRow.id == item_id)
                .with_for_update()
            ).scalar_one_or_none()
            if item_row is None:
                raise AssessmentItemNotFoundError(item_id)
            if item_row.version != base_version:
                raise CourseStateError(
                    f"Version conflict: item is v{item_row.version}, "
                    f"edit used base_version {base_version}"
                )

            module_ids = {str(m["id"]) for m in existing_course_doc.get("modules", [])}
            target_module = str(body.get("module_id") or item_row.module_id)
            if target_module not in module_ids:
                raise CourseValidationError(
                    f"Unknown module_id: {target_module}",
                    [{"path": "$.module_id", "message": "Unknown module_id"}],
                )
            new_item_ver = item_row.version + 1
            candidate = {
                k: deepcopy(v) for k, v in body.items() if k not in {"base_version", "claims"}
            }
            candidate["id"] = item_row.id
            candidate["course_id"] = course.id
            candidate["module_id"] = target_module
            candidate["meta"] = {
                **dict(item_row.doc.get("meta") or {}),
                "version": new_item_ver,
                "edited_by_human": True,
            }
            if "claims" in body:
                candidate["claims"] = self._verify_client_claims(body["claims"], pack)
            self._validate("assessment-item", candidate)
            lesson_modules = dict(
                session.execute(
                    select(LessonRow.id, LessonRow.module_id).where(
                        LessonRow.course_id == course_id
                    )
                ).all()
            )
            self._validate_assessment_cross_refs(
                candidate, course_doc=existing_course_doc, lesson_modules=lesson_modules
            )

            item_row.module_id = target_module
            item_row.lesson_id = str(candidate["lesson_id"]) if candidate.get("lesson_id") else None
            item_row.version = new_item_ver
            item_row.doc = candidate
            item_row.updated_at = now
            course.version += 1
            course.updated_at = now
            session.flush()
            self._refresh_qa_and_snapshot(
                session, course=course, actor_id=actor.id, reason="assessment_item.updated"
            )
            session.add(
                build_entry(
                    action="assessment_item.updated",
                    target_kind="assessment_item",
                    target_id=item_id,
                    actor_id=actor.id,
                    actor_email=actor.email,
                    details={"course_id": course.id, "version": new_item_ver},
                )
            )
            session.commit()
            return deepcopy(candidate)

    def delete_assessment_item(self, course_id: str, item_id: str, *, actor: User) -> None:
        self._sync_finished_runs(course_id)
        with self._factory() as session:
            course, _ = self._require_editable_course(session, course_id)
            item_row = session.execute(
                select(AssessmentItemRow).where(
                    AssessmentItemRow.course_id == course_id, AssessmentItemRow.id == item_id
                )
            ).scalar_one_or_none()
            if item_row is None:
                raise AssessmentItemNotFoundError(item_id)
            session.delete(item_row)
            course.version += 1
            course.updated_at = utcnow()
            session.flush()
            self._refresh_qa_and_snapshot(
                session, course=course, actor_id=actor.id, reason="assessment_item.deleted"
            )
            session.add(
                build_entry(
                    action="assessment_item.deleted",
                    target_kind="assessment_item",
                    target_id=item_id,
                    actor_id=actor.id,
                    actor_email=actor.email,
                    details={"course_id": course.id},
                )
            )
            session.commit()

    def reorder_assessment_items(
        self, course_id: str, item_ids: list[str], *, actor: User
    ) -> list[dict[str, Any]]:
        if len(item_ids) != len(set(item_ids)) or not item_ids:
            raise CourseValidationError(
                "item_ids must be a non-empty list of unique assessment item ids",
                [{"path": "$.item_ids", "message": "Expected unique non-empty ids"}],
            )
        self._sync_finished_runs(course_id)
        now = utcnow()
        with self._factory() as session:
            course, _ = self._require_editable_course(session, course_id)
            rows = {
                row.id: row
                for row in session.scalars(
                    select(AssessmentItemRow).where(AssessmentItemRow.course_id == course_id)
                ).all()
            }
            if set(item_ids) != set(rows.keys()):
                raise CourseValidationError(
                    "item_ids must include every assessment item in the course",
                    [{"path": "$.item_ids", "message": "Ids do not match course assessment items"}],
                )
            for idx, item_id in enumerate(item_ids):
                rows[item_id].order_index = idx
                rows[item_id].updated_at = now
            course.version += 1
            course.updated_at = now
            session.flush()
            self._refresh_qa_and_snapshot(
                session, course=course, actor_id=actor.id, reason="assessment_item.reordered"
            )
            session.add(
                build_entry(
                    action="assessment_item.reordered",
                    target_kind="course",
                    target_id=course.id,
                    actor_id=actor.id,
                    actor_email=actor.email,
                    details={"count": len(item_ids)},
                )
            )
            session.commit()
            return [deepcopy(rows[iid].doc) for iid in item_ids]

    def list_versions(self, course_id: str) -> list[dict[str, Any]]:
        self._sync_finished_runs(course_id)
        with self._factory() as session:
            course = session.get(CourseRow, course_id)
            if course is None:
                raise CourseNotFoundError(course_id)
            return list_version_summaries(session, course_id)

    def compare_versions(
        self, course_id: str, *, from_version: int, to_version: int
    ) -> dict[str, Any]:
        self._sync_finished_runs(course_id)
        with self._factory() as session:
            course = session.get(CourseRow, course_id)
            if course is None:
                raise CourseNotFoundError(course_id)
            return compare_course_versions(
                session,
                course_id=course_id,
                from_version=from_version,
                to_version=to_version,
            )

    def submit_review(self, course_id: str, body: dict[str, Any], *, actor: User) -> dict[str, Any]:
        extra = set(body.keys()) - _REVIEW_ALLOWED
        if extra or "decision" not in body:
            raise CourseValidationError(
                "Invalid review payload",
                [{"path": "$", "message": f"Invalid keys; extra={sorted(extra)}"}],
            )
        decision = body["decision"]
        if decision not in {"approved", "rejected", "changes_requested"}:
            raise CourseValidationError(
                f"Invalid review decision: {decision!r}",
                [
                    {
                        "path": "$.decision",
                        "message": "Expected approved, rejected, or changes_requested",
                    }
                ],
            )
        comment = body.get("comment")
        if comment is not None and (
            not isinstance(comment, str) or not comment.strip() or len(comment) > 4000
        ):
            raise CourseValidationError(
                "comment must be a non-blank string up to 4000 characters",
                [{"path": "$.comment", "message": "Invalid comment"}],
            )
        if decision in {"changes_requested", "rejected"} and not (
            isinstance(comment, str) and comment.strip()
        ):
            raise CourseValidationError(
                "A review comment is required when requesting changes or rejecting",
                [{"path": "$.comment", "message": "Comment is required"}],
            )
        raw_lesson_comments = body.get("lesson_comments")
        if raw_lesson_comments is not None and not isinstance(raw_lesson_comments, list):
            raise CourseValidationError(
                "lesson_comments must be a list",
                [{"path": "$.lesson_comments", "message": "Expected array"}],
            )

        self._sync_finished_runs(course_id)
        now = utcnow()
        with self._factory() as session:
            course = session.execute(
                select(CourseRow).where(CourseRow.id == course_id).with_for_update()
            ).scalar_one_or_none()
            if course is None:
                raise CourseNotFoundError(course_id)
            self._require_no_active_run(session, course_id)
            if course.status != "in_review":
                raise CourseStateError(
                    f"Course must be in_review to submit review (status: {course.status})"
                )
            if course.course_doc is None or course.qa_report_doc is None:
                raise CourseStateError("Course has no generated QA report yet")

            lessons_map, items_map = self._load_child_docs(session, course.id)
            if raw_lesson_comments:
                for idx, entry in enumerate(raw_lesson_comments):
                    if (
                        not isinstance(entry, dict)
                        or set(entry.keys()) != {"lesson_id", "comment"}
                        or entry["lesson_id"] not in lessons_map
                        or not isinstance(entry["comment"], str)
                        or not entry["comment"].strip()
                    ):
                        raise CourseValidationError(
                            "Invalid lesson comment entry",
                            [
                                {
                                    "path": f"$.lesson_comments[{idx}]",
                                    "message": "Unknown lesson_id or blank comment",
                                }
                            ],
                        )

            prev_round = int((course.qa_report_doc.get("review") or {}).get("round", 0))
            next_round = prev_round + 1
            started_by_actor = (
                session.execute(
                    select(RunRow.id)
                    .where(RunRow.course_id == course.id, RunRow.started_by == actor.id)
                    .limit(1)
                ).first()
                is not None
            )
            self_approval = bool((course.created_by == actor.id) or started_by_actor)
            review_doc: dict[str, Any] = {
                "status": decision,
                "reviewer_id": actor.id,
                "decided_at": _iso_utc(now),
                "round": next_round,
                "self_approval": self_approval,
            }
            if isinstance(comment, str) and comment.strip():
                review_doc["comment"] = comment.strip()
            if raw_lesson_comments:
                review_doc["lesson_comments"] = [
                    {"lesson_id": str(e["lesson_id"]), "comment": str(e["comment"]).strip()}
                    for e in raw_lesson_comments
                ]

            new_ver = course.version + 1
            course.status = decision
            course.version = new_ver
            course.updated_at = now
            updated_course_doc = {**course.course_doc, "status": decision}
            updated_course_doc["meta"] = {
                **dict(updated_course_doc.get("meta") or {}),
                "version": new_ver,
            }
            self._validate("course", updated_course_doc)
            course.course_doc = updated_course_doc

            updated_qa = {
                **course.qa_report_doc,
                "course_version": new_ver,
                "review": review_doc,
            }
            self._validate("qa-report", updated_qa)
            course.qa_report_doc = updated_qa
            record_course_version(
                session,
                course=course,
                actor_id=actor.id,
                reason=f"review.{decision}",
                lessons=lessons_map,
                assessment_items=items_map,
            )
            session.add(
                build_entry(
                    action=f"course.review_{decision}",
                    target_kind="course",
                    target_id=course.id,
                    actor_id=actor.id,
                    actor_email=actor.email,
                    details={
                        "decision": decision,
                        "round": next_round,
                        "self_approval": self_approval,
                    },
                )
            )
            session.commit()
            return review_doc

    def submit_for_review(self, course_id: str, *, actor: User) -> dict[str, Any]:
        self._sync_finished_runs(course_id)
        now = utcnow()
        with self._factory() as session:
            course, existing_course_doc = self._require_editable_course(session, course_id)
            if course.status != "changes_requested":
                raise CourseStateError(
                    f"Only changes_requested courses can re-submit (status: {course.status})"
                )
            prev_round = int(((course.qa_report_doc or {}).get("review") or {}).get("round", 0))
            next_review: dict[str, Any] = {"status": "pending"}
            if prev_round >= 1:
                next_review["round"] = prev_round

            new_ver = course.version + 1
            course.status = "in_review"
            course.version = new_ver
            course.updated_at = now
            course.course_doc = {
                **existing_course_doc,
                "status": "in_review",
                "meta": {**dict(existing_course_doc.get("meta") or {}), "version": new_ver},
            }
            self._validate("course", course.course_doc)
            self._refresh_qa_and_snapshot(
                session,
                course=course,
                actor_id=actor.id,
                reason="review.resubmitted",
                review_override=next_review,
            )
            session.add(
                build_entry(
                    action="course.submitted_for_review",
                    target_kind="course",
                    target_id=course.id,
                    actor_id=actor.id,
                    actor_email=actor.email,
                    details={"version": new_ver, "previous_round": prev_round},
                )
            )
            session.commit()
        return self.get_course(course_id)

    def start_export(self, course_id: str, *, actor: User) -> dict[str, Any]:
        self._sync_finished_runs(course_id)
        now = utcnow()
        with self._factory() as session:
            course = session.execute(
                select(CourseRow).where(CourseRow.id == course_id).with_for_update()
            ).scalar_one_or_none()
            if course is None:
                raise CourseNotFoundError(course_id)
            self._require_no_active_run(session, course_id)
            if course.status != "approved":
                raise CourseStateError(
                    "Course must be approved by a Domain Reviewer before export (PRD §8)."
                )
            job = ExportJobRow(
                id=new_id("exp"),
                course_id=course.id,
                course_version=course.version,
                status="queued",
                requested_by=actor.id,
                download_url=None,
                expires_at=None,
                created_at=now,
                updated_at=now,
            )
            session.add(job)
            session.add(
                build_entry(
                    action="export.requested",
                    target_kind="export",
                    target_id=job.id,
                    actor_id=actor.id,
                    actor_email=actor.email,
                    details={"course_id": course.id, "course_version": course.version},
                )
            )
            session.commit()
            return {"id": job.id, "course_id": job.course_id, "status": job.status}

    def get_export(self, export_id: str) -> dict[str, Any]:
        with self._factory() as session:
            job = session.get(ExportJobRow, export_id)
            if job is None:
                raise ExportNotFoundError(export_id)
            out: dict[str, Any] = {
                "id": job.id,
                "course_id": job.course_id,
                "status": job.status,
            }
            if job.download_url:
                out["download_url"] = job.download_url
            if job.expires_at is not None:
                out["expires_at"] = _iso_utc(job.expires_at)
            return out


def get_course_service(request: Request) -> CourseService:
    """FastAPI dependency returning the app-scoped CourseService."""
    return cast(CourseService, request.app.state.courses)
