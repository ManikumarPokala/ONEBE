"""Liveness and readiness."""

from __future__ import annotations

import logging
from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from onebe_api import __version__
from onebe_api.config import Settings, get_settings
from onebe_api.db import ping
from onebe_api.errors import problem

router = APIRouter(tags=["system"])
log = logging.getLogger(__name__)


class Health(BaseModel):
    status: Literal["ok"]
    version: str


@router.get("/health", response_model=Health)
def health() -> Health:
    """Liveness: the process is up. No dependencies are checked."""
    return Health(status="ok", version=__version__)


@router.get("/ready", response_model=Health, responses={503: {"description": "Not ready"}})
def ready(settings: Annotated[Settings, Depends(get_settings)]) -> Health | JSONResponse:
    """Readiness: dependencies are reachable (the database, when configured)."""
    if settings.database_url:
        try:
            ping(settings.database_url)
        except Exception:
            log.exception("Readiness check: database unreachable")
            return problem(503, "Service Unavailable", "Database unreachable")
    return Health(status="ok", version=__version__)
