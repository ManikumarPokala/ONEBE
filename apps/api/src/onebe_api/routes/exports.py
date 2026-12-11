"""Export job lookup endpoint (contracts/openapi.yaml)."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Path

from onebe_api.courses import CourseService, get_course_service
from onebe_api.routes.courses import ID_PATTERN
from onebe_api.security import ALL_ROLES, User, require_roles

router = APIRouter(prefix="/api/v1/exports", tags=["export"])


@router.get("/{export_id}", response_model=dict[str, Any])
def get_export(
    export_id: Annotated[str, Path(pattern=ID_PATTERN)],
    _: Annotated[User, Depends(require_roles(*ALL_ROLES))],
    courses: Annotated[CourseService, Depends(get_course_service)],
) -> dict[str, Any]:
    return courses.get_export(export_id)
