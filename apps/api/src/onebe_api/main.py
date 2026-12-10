"""FastAPI application factory."""

from __future__ import annotations

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from onebe_api import __version__, errors
from onebe_api.config import Settings, get_settings
from onebe_api.routes import auth, system
from onebe_api.security import SessionStore


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    logging.basicConfig(level=settings.log_level)
    # Interactive docs only where people develop; the contract lives in contracts/openapi.yaml.
    docs = not settings.is_deployed
    app = FastAPI(
        title="ONEBE API",
        version=__version__,
        docs_url="/docs" if docs else None,
        redoc_url=None,
        openapi_url="/openapi.json" if docs else None,
    )
    app.state.settings = settings
    app.state.sessions = SessionStore(
        settings.session_idle_seconds, settings.session_absolute_seconds
    )
    app.dependency_overrides[get_settings] = lambda: settings
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.web_origin],
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE"],
        allow_headers=["Content-Type", "X-CSRF-Token"],
    )
    errors.install(app)
    app.include_router(system.router)
    app.include_router(auth.router)
    return app


def app_factory() -> FastAPI:
    """Entry point for uvicorn: `uvicorn onebe_api.main:app_factory --factory`."""
    return create_app()
