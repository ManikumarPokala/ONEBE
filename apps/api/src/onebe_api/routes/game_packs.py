"""Game pack discovery endpoints (E04-S01 to E04-S04)."""

from __future__ import annotations

import copy
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict

from onebe_api.game_packs import GamePackRegistry, get_game_pack_registry
from onebe_api.security import ALL_ROLES, Role, User, require_roles

router = APIRouter(prefix="/api/v1/game-packs", tags=["game-packs"])


class GamePackSummaryOut(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str
    name: str
    patch_version: str
    enabled: bool


@router.get("", response_model=list[GamePackSummaryOut])
def list_game_packs(
    _: Annotated[User, Depends(require_roles(*ALL_ROLES))],
    registry: Annotated[GamePackRegistry, Depends(get_game_pack_registry)],
) -> list[GamePackSummaryOut]:
    """Return all enabled game packs available for course creation."""
    return [GamePackSummaryOut(**item) for item in registry.list_summaries(include_disabled=False)]


@router.get("/{pack_id}", response_model=dict[str, Any])
def get_game_pack(
    pack_id: str,
    user: Annotated[User, Depends(require_roles(*ALL_ROLES))],
    registry: Annotated[GamePackRegistry, Depends(get_game_pack_registry)],
) -> dict[str, Any]:
    """Return a validated game pack definition. Disabled packs are visible to Admins only."""
    include_disabled = Role.ADMIN in user.roles
    pack = registry.get(pack_id, include_disabled=include_disabled)
    if pack is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Game pack not found")
    return copy.deepcopy(pack.raw)
