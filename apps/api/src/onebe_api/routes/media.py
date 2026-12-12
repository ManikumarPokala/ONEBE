"""Phase 5 media production, storyboard scene, and asset library routes (openapi.yaml 0.6.0)."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Body, Depends, Path, Query, Response
from pydantic import BaseModel, ConfigDict, Field

from onebe_api.audio_mixing import AudioMixOptions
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
    narration_enabled: bool = True
    voice: str | None = Field(default=None, min_length=2, max_length=40, pattern=r"^[a-z0-9_]+$")
    speed: float = Field(default=1.0, ge=0.75, le=1.35)
    narration_volume: float = Field(default=1.0, ge=0.25, le=1.5)
    music_enabled: bool = False
    music_volume: float = Field(default=0.18, ge=0.05, le=0.5)
    visual_style: str = Field(default="auto", min_length=2, max_length=40, pattern=r"^[a-z0-9_]+$")
    export_profile: str = Field(
        default="hd_landscape", min_length=2, max_length=40, pattern=r"^[a-z0-9_]+$"
    )


class PreviewNarrationIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    lesson_id: str | None = Field(default=None, pattern=ID_PATTERN)
    scene_id: str | None = Field(default=None, pattern=ID_PATTERN)
    text: str | None = Field(default=None, min_length=1, max_length=1200, pattern=r"\S")
    voice: str | None = Field(default=None, min_length=2, max_length=40, pattern=r"^[a-z0-9_]+$")
    speed: float = Field(default=1.0, ge=0.75, le=1.35)


@router.get("/media/voices", response_model=dict[str, Any])
def list_media_voices(
    _: Annotated[User, Depends(require_roles(*ALL_ROLES))],
    media: Annotated[MediaService, Depends(get_media_service)],
) -> dict[str, Any]:
    return media.get_voice_catalog()


@router.get("/media/styles", response_model=dict[str, Any])
def list_media_styles(
    _: Annotated[User, Depends(require_roles(*ALL_ROLES))],
    media: Annotated[MediaService, Depends(get_media_service)],
) -> dict[str, Any]:
    return media.get_visual_catalog()


@router.get("/courses/{course_id}/scenes/{scene_id}/preview")
def preview_scene_frame(
    course_id: Annotated[str, Path(pattern=ID_PATTERN)],
    scene_id: Annotated[str, Path(pattern=ID_PATTERN)],
    _: Annotated[User, Depends(require_roles(*ALL_ROLES))],
    media: Annotated[MediaService, Depends(get_media_service)],
    visual_style: Annotated[
        str, Query(min_length=2, max_length=40, pattern=r"^[a-z0-9_]+$")
    ] = "auto",
    export_profile: Annotated[
        str, Query(min_length=2, max_length=40, pattern=r"^[a-z0-9_]+$")
    ] = "hd_landscape",
    v: Annotated[int | None, Query(ge=1)] = None,
) -> Response:
    del v
    png_bytes, resolved_style, resolved_profile = media.render_scene_preview(
        course_id,
        scene_id,
        visual_style=visual_style,
        export_profile=export_profile,
    )
    return Response(
        content=png_bytes,
        media_type="image/png",
        headers={
            "Cache-Control": "private, no-store",
            "X-Onebe-Visual-Style": resolved_style,
            "X-Onebe-Export-Profile": resolved_profile,
        },
    )


@router.post(
    "/courses/{course_id}/media/preview-narration",
    dependencies=[Depends(verify_csrf)],
)
def preview_narration(
    course_id: Annotated[str, Path(pattern=ID_PATTERN)],
    actor: Annotated[User, Depends(require_roles(Role.DESIGNER))],
    media: Annotated[MediaService, Depends(get_media_service)],
    body: PreviewNarrationIn | None = None,
) -> Response:
    del actor
    req = body or PreviewNarrationIn()
    wav_bytes, duration_s, provider, voice_id = media.preview_narration(
        course_id,
        lesson_id=req.lesson_id,
        scene_id=req.scene_id,
        text=req.text,
        voice=req.voice,
        speed=req.speed,
    )
    return Response(
        content=wav_bytes,
        media_type="audio/wav",
        headers={
            "Cache-Control": "private, no-store",
            "X-Onebe-Audio-Duration": f"{duration_s:.3f}",
            "X-Onebe-Tts-Provider": provider,
            "X-Onebe-Voice": voice_id,
        },
    )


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
    default_voice = str(media.get_voice_catalog()["default_voice"])
    audio_options = AudioMixOptions(
        narration_enabled=req.narration_enabled,
        voice=req.voice or default_voice,
        speed=req.speed,
        narration_volume=req.narration_volume,
        music_enabled=req.music_enabled,
        music_volume=req.music_volume,
    )
    return media.produce_media(
        course_id,
        actor=actor,
        lesson_id=req.lesson_id,
        scene_ids=req.scene_ids,
        reuse_clips=req.reuse_clips,
        audio_options=audio_options,
        visual_style=req.visual_style,
        export_profile=req.export_profile,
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
