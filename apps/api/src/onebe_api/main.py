"""FastAPI application factory."""

from __future__ import annotations

import tempfile
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import cast

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from onebe_api import __version__, errors
from onebe_api.admin_settings import AdminSettingsService
from onebe_api.agents import MediaProductionAgent, build_phase3_registry, build_phase3_schemas
from onebe_api.audit import AuditService
from onebe_api.cloud_run_jobs import CloudRunJobRunner
from onebe_api.config import AuthMode, Settings, get_settings
from onebe_api.courses import (
    CourseService,
    InlineRunRunner,
    RunScheduler,
    ThreadSafeInlineDispatcher,
    build_process_model_client,
)
from onebe_api.db import (
    build_engine,
    create_sqlite_schema,
    get_engine,
    make_session_factory,
    upgrade_head,
)
from onebe_api.engine import WorkflowEngine
from onebe_api.engine.config import EngineSettings
from onebe_api.engine.runtime import build_runtime
from onebe_api.export_service import ExportService
from onebe_api.game_packs import GamePackRegistry, resolve_game_packs_dir
from onebe_api.logging_config import configure_logging
from onebe_api.media_service import MediaService
from onebe_api.oidc import GoogleOIDCClient
from onebe_api.routes import admin, auth, courses, exports, game_packs, media, runs, system
from onebe_api.schemas import resolve_schemas_dir
from onebe_api.security import DatabaseSessionStore
from onebe_api.security_headers import SecurityHeadersMiddleware
from onebe_api.storage import GcsHttpObjectStorage, LocalFilesystemStorage, ObjectStorage
from onebe_api.tts import build_tts_provider
from onebe_api.users import UserService


@asynccontextmanager
async def _lifespan(app: FastAPI) -> AsyncIterator[None]:
    try:
        yield
    finally:
        runner = getattr(app.state, "run_runner", None)
        if runner is not None:
            runner.shutdown()
        storage = getattr(app.state, "storage", None)
        close_fn = getattr(storage, "close", None)
        if callable(close_fn):
            close_fn()


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level, json_format=settings.structured_logging_enabled)
    # Interactive docs only where people develop; the contract lives in contracts/openapi.yaml.
    docs = not settings.is_deployed
    app = FastAPI(
        title="ONEBE API",
        version=__version__,
        docs_url="/docs" if docs else None,
        redoc_url=None,
        openapi_url="/openapi.json" if docs else None,
        lifespan=_lifespan,
    )
    app.state.settings = settings

    if settings.database_url:
        if settings.auto_migrate:
            upgrade_head(settings.database_url)
        engine = get_engine(settings.database_url)
        ephemeral_sqlite = False
    else:
        # Isolated ephemeral SQLite store for unit tests and zero-setup local dev.
        engine = build_engine("sqlite+pysqlite:///:memory:")
        create_sqlite_schema(engine)
        ephemeral_sqlite = True

    session_factory = make_session_factory(engine)
    audit_service = AuditService(session_factory)
    user_service = UserService(
        session_factory, audit_service, allowed_domains=settings.allowed_domain_set
    )
    session_store = DatabaseSessionStore(
        session_factory,
        settings.session_idle_seconds,
        settings.session_absolute_seconds,
    )

    if ephemeral_sqlite and settings.auth_mode is AuthMode.DEV:
        user_service.ensure_dev_users(auth.DEV_USERS)

    schemas_dir = resolve_schemas_dir(settings.contracts_schemas_dir)
    packs_dir = resolve_game_packs_dir(settings.game_packs_dir)
    pack_registry = GamePackRegistry.from_dir(packs_dir, schemas_dir=schemas_dir)
    admin_settings_service = AdminSettingsService(
        session_factory, settings=settings, game_packs=pack_registry
    )
    pack_registry.set_enabled_overrides_loader(admin_settings_service.get_game_pack_overrides)
    model_client = build_process_model_client(settings, pack_registry)
    phase3_registry = build_phase3_registry(
        session_factory=session_factory,
        game_packs=pack_registry,
        model=model_client,
    )
    phase3_schemas = build_phase3_schemas()

    app.state.engine = engine
    app.state.session_factory = session_factory
    app.state.audit = audit_service
    app.state.users = user_service
    app.state.sessions = session_store
    app.state.schemas_dir = schemas_dir
    app.state.game_packs = pack_registry
    app.state.model_client = model_client

    course_service_holder: list[CourseService] = []
    if settings.inline_execution_enabled or not settings.database_url:
        dispatcher = ThreadSafeInlineDispatcher()
        workflow_engine = WorkflowEngine(
            session_factory=session_factory,
            registry=phase3_registry,
            schemas=phase3_schemas,
            dispatcher=dispatcher,
            settings=EngineSettings(),
        )
        run_runner: RunScheduler | None = InlineRunRunner(
            session_factory=session_factory,
            engine=workflow_engine,
            dispatcher=dispatcher,
            on_run_settled=lambda run_id: (
                course_service_holder[0].materialize_run_outputs(run_id)
                if course_service_holder
                else None
            ),
        )
    else:
        runtime = build_runtime(
            settings,
            registry=phase3_registry,
            schemas=phase3_schemas,
        )
        workflow_engine = runtime.engine
        run_runner = (
            CloudRunJobRunner(job_name=settings.worker_job_name)
            if settings.worker_job_name
            else None
        )

    object_storage: ObjectStorage
    if settings.gcs_bucket:
        object_storage = GcsHttpObjectStorage(
            bucket=settings.gcs_bucket,
            endpoint=settings.gcs_endpoint,
            auth_token=settings.gcs_auth_token,
        )
    else:
        if settings.media_storage_dir:
            storage_root = Path(settings.media_storage_dir)
        elif ephemeral_sqlite:
            storage_root = Path(tempfile.mkdtemp(prefix="onebe-media-"))
        else:
            candidate = Path(".data/media")
            try:
                candidate.mkdir(parents=True, exist_ok=True)
                storage_root = candidate
            except OSError:
                storage_root = Path(tempfile.gettempdir()) / "onebe-media"
        object_storage = LocalFilesystemStorage(storage_root)
    media_agent = cast(MediaProductionAgent, phase3_registry.get("media_production"))
    tts_provider = build_tts_provider(settings)
    media_service = MediaService(
        session_factory=session_factory,
        game_packs=pack_registry,
        storage=object_storage,
        schemas_dir=schemas_dir,
        media_agent=media_agent,
        tts_provider=tts_provider,
        default_voice=settings.tts_default_voice,
    )

    course_service = CourseService(
        session_factory=session_factory,
        engine=workflow_engine,
        game_packs=pack_registry,
        schemas_dir=schemas_dir,
        runner=run_runner,
        on_scene_regeneration=media_service.regenerate_scene,
    )
    course_service_holder.append(course_service)
    export_service = ExportService(
        session_factory=session_factory,
        game_packs=pack_registry,
        storage=object_storage,
        schemas_dir=schemas_dir,
        media_service=media_service,
    )
    app.state.workflow_engine = workflow_engine
    app.state.run_runner = run_runner
    app.state.courses = course_service
    app.state.storage = object_storage
    app.state.media_service = media_service
    app.state.exports = export_service
    app.state.admin_settings = admin_settings_service

    if settings.google_client_id and settings.google_client_secret and settings.google_redirect_uri:
        app.state.oidc_client = GoogleOIDCClient(
            client_id=settings.google_client_id,
            client_secret=settings.google_client_secret,
            redirect_uri=settings.google_redirect_uri,
            discovery_url=settings.google_discovery_url,
        )
    else:
        app.state.oidc_client = None

    app.dependency_overrides[get_settings] = lambda: settings
    app.add_middleware(SecurityHeadersMiddleware)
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
    app.include_router(admin.router)
    app.include_router(game_packs.router)
    app.include_router(courses.router)
    app.include_router(media.router)
    app.include_router(runs.router)
    app.include_router(exports.router)
    return app


def app_factory() -> FastAPI:
    """Entry point for uvicorn: `uvicorn onebe_api.main:app_factory --factory`."""
    return create_app()
