"""Courses, runs orchestration, output materialization, and local inline runner (Phase 3)."""

from __future__ import annotations

import heapq
import itertools
import logging
import threading
from collections.abc import Callable, Sequence
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Literal, cast

from fastapi import Request
from sqlalchemy import delete, desc, select
from sqlalchemy.orm import Session, sessionmaker

from onebe_api.agents import build_full_steps, build_plan_steps, install_fake_responders
from onebe_api.audit import build_entry
from onebe_api.config import ModelApiStyle, Settings
from onebe_api.engine import (
    CourseNotFoundError as EngineCourseNotFoundError,
)
from onebe_api.engine import (
    InlineDispatcher,
    RunConflictError,
    RunKind,
    RunNotFoundError,
    RunStateError,
    RunStatus,
    RunView,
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
    LessonRow,
    RunRow,
    RunStepRow,
    new_id,
    utcnow,
)
from onebe_api.schemas import ContractValidationError, validate_document
from onebe_api.security import User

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

            if run.kind in {RunKind.FULL.value, RunKind.REGENERATION.value}:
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
                for a_idx, step in enumerate(assessment_steps):
                    if step.output_doc is None:
                        continue
                    item_doc = deepcopy(step.output_doc)
                    item_meta = dict(item_doc.get("meta") or {})
                    item_meta["version"] = course.version
                    item_doc["meta"] = item_meta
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
                        snapshot={
                            "course": course_doc,
                            "qa_report": qa_doc,
                            "lesson_count": len(lesson_docs),
                            "assessment_count": len(assessment_steps),
                        },
                        actor_id=run.started_by,
                        reason=marker,
                        created_at=now,
                    )
                )
                session.commit()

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
                    snapshot={"plan": saved},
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


def get_course_service(request: Request) -> CourseService:
    """FastAPI dependency returning the app-scoped CourseService."""
    return cast(CourseService, request.app.state.courses)
