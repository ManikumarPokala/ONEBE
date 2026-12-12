"""RFC 9457 problem-details responses (contracts/openapi.yaml, Problem)."""

from __future__ import annotations

import logging
from collections.abc import Callable, Coroutine
from http import HTTPStatus
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from onebe_api.audio_mixing import AudioMixingError
from onebe_api.courses import (
    AssessmentItemNotFoundError,
    AssetNotFoundError,
    CourseNotFoundError,
    CourseStateError,
    CourseValidationError,
    ExportNotFoundError,
    InvalidCursorError,
    LessonNotFoundError,
    ModuleNotFoundError,
    PlanNotFoundError,
    QaReportNotFoundError,
    SceneNotFoundError,
    WorkerDispatchError,
)
from onebe_api.engine import RunNotFoundError
from onebe_api.export_service import ExportExpiredError
from onebe_api.media_service import MediaGenerationError
from onebe_api.schemas import ContractValidationError
from onebe_api.storage import StoragePathError
from onebe_api.tts import TtsSynthesisError
from onebe_api.versioning import VersionNotFoundError

PROBLEM_JSON = "application/problem+json"
log = logging.getLogger(__name__)


def status_title(status: int) -> str:
    try:
        return HTTPStatus(status).phrase
    except ValueError:
        return "Error"


def problem(status: int, title: str, detail: str | None = None, **extra: object) -> JSONResponse:
    body: dict[str, object] = {"type": "about:blank", "title": title, "status": status}
    if detail:
        body["detail"] = detail
    body.update(extra)
    return JSONResponse(body, status_code=status, media_type=PROBLEM_JSON)


_DOMAIN_STATUS_MAP: tuple[tuple[type[Exception], int], ...] = (
    (ContractValidationError, 400),
    (InvalidCursorError, 400),
    (StoragePathError, 400),
    (CourseNotFoundError, 404),
    (PlanNotFoundError, 404),
    (LessonNotFoundError, 404),
    (ModuleNotFoundError, 404),
    (AssessmentItemNotFoundError, 404),
    (ExportNotFoundError, 404),
    (SceneNotFoundError, 404),
    (AssetNotFoundError, 404),
    (VersionNotFoundError, 404),
    (QaReportNotFoundError, 404),
    (RunNotFoundError, 404),
    (CourseStateError, 409),
    (ExportExpiredError, 410),
    (WorkerDispatchError, 503),
    (TtsSynthesisError, 503),
    (AudioMixingError, 503),
    (MediaGenerationError, 503),
)


def install(app: FastAPI) -> None:
    @app.exception_handler(CourseValidationError)
    async def _course_validation(_: Request, exc: CourseValidationError) -> JSONResponse:
        extra: dict[str, object] = {"errors": exc.errors} if exc.errors else {}
        return problem(400, "Validation failed", str(exc), **extra)

    for exc_type, code in _DOMAIN_STATUS_MAP:

        def _make_handler(
            status_code: int,
        ) -> Callable[[Request, Exception], Coroutine[Any, Any, JSONResponse]]:
            async def _handler(_: Request, exc: Exception) -> JSONResponse:
                return problem(status_code, status_title(status_code), str(exc))

            return _handler

        app.add_exception_handler(exc_type, _make_handler(code))

    @app.exception_handler(StarletteHTTPException)
    async def _http(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        response = problem(exc.status_code, status_title(exc.status_code), str(exc.detail))
        if exc.headers:
            response.headers.update(exc.headers)
        return response

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError) -> JSONResponse:
        errors = [
            {"path": "/".join(str(p) for p in e["loc"]), "message": e["msg"]} for e in exc.errors()
        ]
        return problem(400, "Validation failed", errors=errors)

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception) -> JSONResponse:
        # Details go to the log, never to the client.
        log.exception("Unhandled error on %s %s", request.method, request.url.path, exc_info=exc)
        return problem(500, status_title(500), "Something went wrong on our side.")
