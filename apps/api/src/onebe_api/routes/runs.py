"""Generation run inspection and resume endpoints (contracts/openapi.yaml)."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Path, status

from onebe_api.courses import CourseService, get_course_service
from onebe_api.csrf import verify_csrf
from onebe_api.routes.courses import ID_PATTERN
from onebe_api.security import ALL_ROLES, Role, User, require_roles

router = APIRouter(prefix="/api/v1/runs", tags=["generation"])


@router.get("/{run_id}", response_model=dict[str, Any])
def get_run(
    run_id: Annotated[str, Path(pattern=ID_PATTERN)],
    _: Annotated[User, Depends(require_roles(*ALL_ROLES))],
    courses: Annotated[CourseService, Depends(get_course_service)],
) -> dict[str, Any]:
    return courses.get_run(run_id)


@router.post(
    "/{run_id}/resume",
    response_model=dict[str, Any],
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(verify_csrf)],
)
def resume_run(
    run_id: Annotated[str, Path(pattern=ID_PATTERN)],
    actor: Annotated[User, Depends(require_roles(Role.DESIGNER))],
    courses: Annotated[CourseService, Depends(get_course_service)],
) -> dict[str, Any]:
    return courses.resume_run(run_id, actor=actor)
