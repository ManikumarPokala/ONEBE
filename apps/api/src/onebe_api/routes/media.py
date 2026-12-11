"""Phase 5 media production, storyboard scene, and asset library routes (openapi.yaml 0.6.0)."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Body, Depends, Path, Query, Response
from pydantic import BaseModel, ConfigDict, Field

from onebe_api.csrf import verify_csrf
from onebe_api.media_service import MediaService, get_media_service
from onebe_api.routes.courses import ID_PATTERN
from onebe_api.security import ALL_ROLES, Role, User, require_roles

router = APIRouter(prefix="/api/v1", tags=["media"])


class ProduceMediaIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    lesson_id: str | None = Field(default=None, pattern=ID_PATTERN)
    scene_ids: list[Annotated[str, Field(pattern=ID_PATTERN)]] | None = None
    reuse_clips: bool = True


@router.get(
    "/courses/{course_id}/lessons/{lesson_id}/scenes",
    response_model=list[dict[str, Any]],
)
def list_lesson_scenes(
    course_id: Annotated[str, Path(pattern=ID_PATTERN)],
    lesson_id: Annotated[str, Path(pattern=ID_PATTERN)],
    _: Annotated[User, Depends(require_roles(*ALL_ROLES))],
    media: Annotated[MediaService, Depends(get_media_service)],
) -> list[dict[str, Any]]:
    return media.list_lesson_scenes(course_id, lesson_id)


@router.put(
    "/courses/{course_id}/scenes/{scene_id}",
    response_model=dict[str, Any],
    dependencies=[Depends(verify_csrf)],
)
def update_scene(
    course_id: Annotated[str, Path(pattern=ID_PATTERN)],
    scene_id: Annotated[str, Path(pattern=ID_PATTERN)],
    body: Annotated[dict[str, Any], Body()],
    actor: Annotated[User, Depends(require_roles(Role.DESIGNER))],
    media: Annotated[MediaService, Depends(get_media_service)],
) -> dict[str, Any]:
    return media.update_scene(course_id, scene_id, body, actor=actor)


@router.post(
    "/courses/{course_id}/media",
    response_model=dict[str, Any],
    dependencies=[Depends(verify_csrf)],
)
def produce_media(
    course_id: Annotated[str, Path(pattern=ID_PATTERN)],
    actor: Annotated[User, Depends(require_roles(Role.DESIGNER))],
    media: Annotated[MediaService, Depends(get_media_service)],
    body: ProduceMediaIn | None = None,
) -> dict[str, Any]:
    req = body or ProduceMediaIn()
    return media.produce_media(
        course_id,
        actor=actor,
        lesson_id=req.lesson_id,
        scene_ids=req.scene_ids,
        reuse_clips=req.reuse_clips,
    )


@router.get("/courses/{course_id}/assets", response_model=list[dict[str, Any]])
def list_course_assets(
    course_id: Annotated[str, Path(pattern=ID_PATTERN)],
    _: Annotated[User, Depends(require_roles(*ALL_ROLES))],
    media: Annotated[MediaService, Depends(get_media_service)],
    lesson_id: Annotated[str | None, Query(pattern=ID_PATTERN)] = None,
    kind: Annotated[str | None, Query(min_length=1, max_length=40)] = None,
) -> list[dict[str, Any]]:
    return media.list_course_assets(course_id, lesson_id=lesson_id, kind=kind)


@router.get("/assets", response_model=list[dict[str, Any]])
def list_assets(
    _: Annotated[User, Depends(require_roles(*ALL_ROLES))],
    media: Annotated[MediaService, Depends(get_media_service)],
    course_id: Annotated[str | None, Query(pattern=ID_PATTERN)] = None,
    game_pack_id: Annotated[str | None, Query(min_length=1, max_length=40, pattern=r"\S")] = None,
    kind: Annotated[str | None, Query(min_length=1, max_length=40)] = None,
    q: Annotated[str | None, Query(min_length=1, max_length=120, pattern=r"\S")] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[dict[str, Any]]:
    return media.list_assets(
        course_id=course_id,
        game_pack_id=game_pack_id,
        kind=kind,
        q=q,
        limit=limit,
        offset=offset,
    )


@router.get("/assets/{asset_id}/content")
def get_asset_content(
    asset_id: Annotated[str, Path(pattern=ID_PATTERN)],
    _: Annotated[User, Depends(require_roles(*ALL_ROLES))],
    media: Annotated[MediaService, Depends(get_media_service)],
) -> Response:
    data, mime_type, filename, sha256 = media.get_asset_content(asset_id)
    return Response(
        content=data,
        media_type=mime_type,
        headers={
            "Cache-Control": "private, no-cache",
            "ETag": f'"{sha256}"',
            "Content-Disposition": f'inline; filename="{filename}"',
        },
    )
