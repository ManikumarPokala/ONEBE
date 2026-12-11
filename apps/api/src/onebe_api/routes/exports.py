"""Export job lookup and ZIP download endpoints (contracts/openapi.yaml 0.7.0)."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Path, Response

from onebe_api.export_service import ExportService, get_export_service
from onebe_api.routes.courses import ID_PATTERN
from onebe_api.security import ALL_ROLES, User, require_roles

router = APIRouter(prefix="/api/v1/exports", tags=["export"])


@router.get("/{export_id}", response_model=dict[str, Any])
def get_export(
    export_id: Annotated[str, Path(pattern=ID_PATTERN)],
    _: Annotated[User, Depends(require_roles(*ALL_ROLES))],
    exports: Annotated[ExportService, Depends(get_export_service)],
) -> dict[str, Any]:
    return exports.get_export(export_id)


@router.get("/{export_id}/download")
def download_export(
    export_id: Annotated[str, Path(pattern=ID_PATTERN)],
    _: Annotated[User, Depends(require_roles(*ALL_ROLES))],
    exports: Annotated[ExportService, Depends(get_export_service)],
) -> Response:
    payload, filename, sha256 = exports.read_export_archive(export_id)
    return Response(
        content=payload,
        media_type="application/zip",
        headers={
            "Cache-Control": "private, no-cache",
            "ETag": f'"{sha256}"',
            "Content-Disposition": f'attachment; filename="{filename}"',
        },
    )
