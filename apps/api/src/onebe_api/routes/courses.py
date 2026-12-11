"""Courses, plans, lessons, assessments, and QA report endpoints (contracts/openapi.yaml)."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from fastapi import APIRouter, Body, Depends, Path, Query, status
from pydantic import BaseModel, ConfigDict

from onebe_api.courses import CourseService, get_course_service
from onebe_api.csrf import verify_csrf
from onebe_api.export_service import ExportService, get_export_service
from onebe_api.security import ALL_ROLES, Role, User, require_roles

router = APIRouter(prefix="/api/v1/courses", tags=["courses"])

# contracts/schemas/common.schema.json#/$defs/id
ID_PATTERN = r"^[a-z]{2,5}_[0-9A-HJKMNP-TV-Z]{26}$"


class ReorderItemsIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    item_ids: list[str]


class StartRunIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    stage: Literal["plan", "full"]


class CourseSummaryOut(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str
    title: str | None = None
    topic: str
    game: str
    game_patch_version: str
    status: str
    updated_at: str


class CoursePageOut(BaseModel):
    model_config = ConfigDict(frozen=True)

    items: list[CourseSummaryOut]
    next_cursor: str | None = None


@router.get("", response_model=CoursePageOut)
def list_courses(
    _: Annotated[User, Depends(require_roles(*ALL_ROLES))],
    courses: Annotated[CourseService, Depends(get_course_service)],
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
    cursor: Annotated[str | None, Query(pattern=r"\S")] = None,
) -> CoursePageOut:
    items, next_cursor = courses.list_courses(limit=limit, cursor=cursor)
    return CoursePageOut(
        items=[CourseSummaryOut(**item) for item in items],
        next_cursor=next_cursor,
    )


@router.post(
    "",
    response_model=CourseSummaryOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_csrf)],
)
def create_course(
    body: Annotated[dict[str, Any], Body()],
    actor: Annotated[User, Depends(require_roles(Role.DESIGNER))],
    courses: Annotated[CourseService, Depends(get_course_service)],
) -> CourseSummaryOut:
    return CourseSummaryOut(**courses.create_course(body, actor=actor))


@router.get("/{course_id}", response_model=dict[str, Any])
def get_course(
    course_id: Annotated[str, Path(pattern=ID_PATTERN)],
    _: Annotated[User, Depends(require_roles(*ALL_ROLES))],
    courses: Annotated[CourseService, Depends(get_course_service)],
) -> dict[str, Any]:
    return courses.get_course(course_id)


@router.put(
    "/{course_id}",
    response_model=dict[str, Any],
    dependencies=[Depends(verify_csrf)],
)
def update_course(
    course_id: Annotated[str, Path(pattern=ID_PATTERN)],
    body: Annotated[dict[str, Any], Body()],
    actor: Annotated[User, Depends(require_roles(Role.DESIGNER))],
    courses: Annotated[CourseService, Depends(get_course_service)],
) -> dict[str, Any]:
    return courses.update_course(course_id, body, actor=actor)


@router.get("/{course_id}/versions", response_model=list[dict[str, Any]])
def list_versions(
    course_id: Annotated[str, Path(pattern=ID_PATTERN)],
    _: Annotated[User, Depends(require_roles(*ALL_ROLES))],
    courses: Annotated[CourseService, Depends(get_course_service)],
) -> list[dict[str, Any]]:
    return courses.list_versions(course_id)


@router.get("/{course_id}/versions/compare", response_model=dict[str, Any])
def compare_versions(
    course_id: Annotated[str, Path(pattern=ID_PATTERN)],
    from_version: Annotated[int, Query(ge=1)],
    to_version: Annotated[int, Query(ge=1)],
    _: Annotated[User, Depends(require_roles(*ALL_ROLES))],
    courses: Annotated[CourseService, Depends(get_course_service)],
) -> dict[str, Any]:
    return courses.compare_versions(course_id, from_version=from_version, to_version=to_version)


@router.get("/{course_id}/plan", response_model=dict[str, Any])
def get_course_plan(
    course_id: Annotated[str, Path(pattern=ID_PATTERN)],
    _: Annotated[User, Depends(require_roles(*ALL_ROLES))],
    courses: Annotated[CourseService, Depends(get_course_service)],
) -> dict[str, Any]:
    return courses.get_course_plan(course_id)


@router.put(
    "/{course_id}/plan",
    response_model=dict[str, Any],
    dependencies=[Depends(verify_csrf)],
)
def update_course_plan(
    course_id: Annotated[str, Path(pattern=ID_PATTERN)],
    body: Annotated[dict[str, Any], Body()],
    actor: Annotated[User, Depends(require_roles(Role.DESIGNER))],
    courses: Annotated[CourseService, Depends(get_course_service)],
) -> dict[str, Any]:
    return courses.update_course_plan(course_id, body, actor=actor)


@router.post(
    "/{course_id}/runs",
    response_model=dict[str, Any],
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(verify_csrf)],
)
def start_generation(
    course_id: Annotated[str, Path(pattern=ID_PATTERN)],
    body: StartRunIn,
    actor: Annotated[User, Depends(require_roles(Role.DESIGNER))],
    courses: Annotated[CourseService, Depends(get_course_service)],
) -> dict[str, Any]:
    return courses.start_generation_run(course_id, stage=body.stage, actor=actor)


@router.post(
    "/{course_id}/regenerations",
    response_model=dict[str, Any],
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(verify_csrf)],
)
def request_regeneration(
    course_id: Annotated[str, Path(pattern=ID_PATTERN)],
    body: Annotated[dict[str, Any], Body()],
    actor: Annotated[User, Depends(require_roles(Role.DESIGNER))],
    courses: Annotated[CourseService, Depends(get_course_service)],
) -> dict[str, Any]:
    return courses.request_regeneration(course_id, body, actor=actor)


@router.get("/{course_id}/history", response_model=list[dict[str, Any]])
def list_runs(
    course_id: Annotated[str, Path(pattern=ID_PATTERN)],
    _: Annotated[User, Depends(require_roles(*ALL_ROLES))],
    courses: Annotated[CourseService, Depends(get_course_service)],
) -> list[dict[str, Any]]:
    return courses.list_runs(course_id)


@router.get("/{course_id}/lessons/{lesson_id}", response_model=dict[str, Any])
def get_lesson(
    course_id: Annotated[str, Path(pattern=ID_PATTERN)],
    lesson_id: Annotated[str, Path(pattern=ID_PATTERN)],
    _: Annotated[User, Depends(require_roles(*ALL_ROLES))],
    courses: Annotated[CourseService, Depends(get_course_service)],
) -> dict[str, Any]:
    return courses.get_lesson(course_id, lesson_id)


@router.put(
    "/{course_id}/lessons/{lesson_id}",
    response_model=dict[str, Any],
    dependencies=[Depends(verify_csrf)],
)
def update_lesson(
    course_id: Annotated[str, Path(pattern=ID_PATTERN)],
    lesson_id: Annotated[str, Path(pattern=ID_PATTERN)],
    body: Annotated[dict[str, Any], Body()],
    actor: Annotated[User, Depends(require_roles(Role.DESIGNER))],
    courses: Annotated[CourseService, Depends(get_course_service)],
) -> dict[str, Any]:
    return courses.update_lesson(course_id, lesson_id, body, actor=actor)


@router.get("/{course_id}/assessment-items", response_model=list[dict[str, Any]])
def list_assessment_items(
    course_id: Annotated[str, Path(pattern=ID_PATTERN)],
    _: Annotated[User, Depends(require_roles(*ALL_ROLES))],
    courses: Annotated[CourseService, Depends(get_course_service)],
) -> list[dict[str, Any]]:
    return courses.list_assessment_items(course_id)


@router.post(
    "/{course_id}/assessment-items",
    response_model=dict[str, Any],
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_csrf)],
)
def create_assessment_item(
    course_id: Annotated[str, Path(pattern=ID_PATTERN)],
    body: Annotated[dict[str, Any], Body()],
    actor: Annotated[User, Depends(require_roles(Role.DESIGNER))],
    courses: Annotated[CourseService, Depends(get_course_service)],
) -> dict[str, Any]:
    return courses.create_assessment_item(course_id, body, actor=actor)


@router.put(
    "/{course_id}/assessment-items/order",
    response_model=list[dict[str, Any]],
    dependencies=[Depends(verify_csrf)],
)
def reorder_assessment_items(
    course_id: Annotated[str, Path(pattern=ID_PATTERN)],
    body: ReorderItemsIn,
    actor: Annotated[User, Depends(require_roles(Role.DESIGNER))],
    courses: Annotated[CourseService, Depends(get_course_service)],
) -> list[dict[str, Any]]:
    return courses.reorder_assessment_items(course_id, body.item_ids, actor=actor)


@router.put(
    "/{course_id}/assessment-items/{item_id}",
    response_model=dict[str, Any],
    dependencies=[Depends(verify_csrf)],
)
def update_assessment_item(
    course_id: Annotated[str, Path(pattern=ID_PATTERN)],
    item_id: Annotated[str, Path(pattern=ID_PATTERN)],
    body: Annotated[dict[str, Any], Body()],
    actor: Annotated[User, Depends(require_roles(Role.DESIGNER))],
    courses: Annotated[CourseService, Depends(get_course_service)],
) -> dict[str, Any]:
    return courses.update_assessment_item(course_id, item_id, body, actor=actor)


@router.delete(
    "/{course_id}/assessment-items/{item_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(verify_csrf)],
)
def delete_assessment_item(
    course_id: Annotated[str, Path(pattern=ID_PATTERN)],
    item_id: Annotated[str, Path(pattern=ID_PATTERN)],
    actor: Annotated[User, Depends(require_roles(Role.DESIGNER))],
    courses: Annotated[CourseService, Depends(get_course_service)],
) -> None:
    courses.delete_assessment_item(course_id, item_id, actor=actor)


@router.get("/{course_id}/qa-report", response_model=dict[str, Any])
def get_qa_report(
    course_id: Annotated[str, Path(pattern=ID_PATTERN)],
    _: Annotated[User, Depends(require_roles(*ALL_ROLES))],
    courses: Annotated[CourseService, Depends(get_course_service)],
) -> dict[str, Any]:
    return courses.get_qa_report(course_id)


@router.post(
    "/{course_id}/reviews",
    response_model=dict[str, Any],
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_csrf)],
)
def submit_review(
    course_id: Annotated[str, Path(pattern=ID_PATTERN)],
    body: Annotated[dict[str, Any], Body()],
    actor: Annotated[User, Depends(require_roles(Role.REVIEWER))],
    courses: Annotated[CourseService, Depends(get_course_service)],
) -> dict[str, Any]:
    return courses.submit_review(course_id, body, actor=actor)


@router.post(
    "/{course_id}/submit-review",
    response_model=dict[str, Any],
    dependencies=[Depends(verify_csrf)],
)
def submit_for_review(
    course_id: Annotated[str, Path(pattern=ID_PATTERN)],
    actor: Annotated[User, Depends(require_roles(Role.DESIGNER))],
    courses: Annotated[CourseService, Depends(get_course_service)],
) -> dict[str, Any]:
    return courses.submit_for_review(course_id, actor=actor)


@router.get("/{course_id}/exports", response_model=list[dict[str, Any]])
def list_course_exports(
    course_id: Annotated[str, Path(pattern=ID_PATTERN)],
    _: Annotated[User, Depends(require_roles(*ALL_ROLES))],
    exports: Annotated[ExportService, Depends(get_export_service)],
) -> list[dict[str, Any]]:
    return exports.list_course_exports(course_id)


@router.post(
    "/{course_id}/exports",
    response_model=dict[str, Any],
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(verify_csrf)],
)
def start_export(
    course_id: Annotated[str, Path(pattern=ID_PATTERN)],
    actor: Annotated[User, Depends(require_roles(Role.DESIGNER))],
    courses: Annotated[CourseService, Depends(get_course_service)],
    exports: Annotated[ExportService, Depends(get_export_service)],
) -> dict[str, Any]:
    return exports.start_export(course_id, actor=actor, course_sync=courses._sync_finished_runs)
