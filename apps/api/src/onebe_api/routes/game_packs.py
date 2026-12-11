"""Game pack discovery endpoints (E04-S01 to E04-S04)."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from pydantic import BaseModel, ConfigDict

from onebe_api.admin_settings import AdminSettingsService, get_admin_settings_service
from onebe_api.csrf import verify_csrf
from onebe_api.game_packs import GamePackRegistry, get_game_pack_registry
from onebe_api.security import ALL_ROLES, Role, User, require_roles

router = APIRouter(prefix="/api/v1/game-packs", tags=["game-packs"])

# contracts/schemas/common.schema.json#/$defs/gamePackId
GAME_PACK_ID_PATTERN = r"^[a-z0-9]+(-[a-z0-9]+)*$"
GAME_PACK_ID_MAX_LENGTH = 40


class GamePackSummaryOut(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str
    name: str
    patch_version: str
    enabled: bool


class GamePackToggleIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool


@router.get("", response_model=list[GamePackSummaryOut])
def list_game_packs(
    user: Annotated[User, Depends(require_roles(*ALL_ROLES))],
    registry: Annotated[GamePackRegistry, Depends(get_game_pack_registry)],
    include_disabled: Annotated[bool, Query()] = False,
) -> list[GamePackSummaryOut]:
    """Enabled game packs; Admins may pass include_disabled=true to list every pack (S17)."""
    if include_disabled and Role.ADMIN not in user.roles:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only Admins can list disabled game packs")
    return [
        GamePackSummaryOut(**item)
        for item in registry.list_summaries(include_disabled=include_disabled)
    ]


@router.get("/{pack_id}", response_model=dict[str, Any])
def get_game_pack(
    pack_id: Annotated[str, Path(pattern=GAME_PACK_ID_PATTERN, max_length=GAME_PACK_ID_MAX_LENGTH)],
    user: Annotated[User, Depends(require_roles(*ALL_ROLES))],
    registry: Annotated[GamePackRegistry, Depends(get_game_pack_registry)],
) -> dict[str, Any]:
    """Return a validated game pack definition. Disabled packs are visible to Admins only."""
    include_disabled = Role.ADMIN in user.roles
    pack = registry.get(pack_id, include_disabled=include_disabled)
    if pack is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Game pack not found")
    doc = pack.to_document()
    doc["enabled"] = registry.is_enabled(pack)
    return doc


@router.put(
    "/{pack_id}",
    response_model=GamePackSummaryOut,
    dependencies=[Depends(verify_csrf)],
)
def toggle_game_pack(
    pack_id: Annotated[str, Path(pattern=GAME_PACK_ID_PATTERN, max_length=GAME_PACK_ID_MAX_LENGTH)],
    body: GamePackToggleIn,
    actor: Annotated[User, Depends(require_roles(Role.ADMIN))],
    settings_svc: Annotated[AdminSettingsService, Depends(get_admin_settings_service)],
) -> GamePackSummaryOut:
    """Enable or disable a game pack (Admin only, E20-S02)."""
    updated = settings_svc.set_game_pack_enabled(pack_id, enabled=body.enabled, actor=actor)
    return GamePackSummaryOut(**updated)
