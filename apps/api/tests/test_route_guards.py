"""Every route declares its roles or is explicitly public (PRD §3, §12; ADR 0008)."""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, FastAPI, WebSocket
from fastapi.testclient import TestClient
from starlette.requests import Request
from starlette.responses import PlainTextResponse
from starlette.types import Receive, Scope, Send

from onebe_api.config import Settings
from onebe_api.csrf import verify_csrf
from onebe_api.main import create_app
from onebe_api.security import Role, User, require_roles

from .conftest import sign_in
from .routes import inventory, violations


def test_every_route_follows_the_access_rules(settings: Settings) -> None:
    app = create_app(settings)
    infos, _ = inventory(app)
    assert any(i.path.startswith("/api/") for i in infos), "no /api routes found"
    # Cross-check the walker against FastAPI's own view, so a framework change cannot hide routes.
    assert {i.path for i in infos if i.path != "/openapi.json"} >= set(app.openapi()["paths"])
    assert violations(app) == []


def test_the_check_catches_routes_that_escape_it(settings: Settings) -> None:
    """The guard test must fail for each way a route can be added without a guard."""
    app: FastAPI = create_app(settings)

    @app.get("/api/v1/unguarded")
    def unguarded() -> dict[str, str]:
        return {}

    @app.get("/admin-panel")
    def outside_api() -> dict[str, str]:
        return {}

    @app.post("/api/v1/no-csrf")
    def no_csrf(_: Annotated[User, Depends(require_roles(Role.ADMIN))]) -> None:
        return None

    def plain(_: Request) -> PlainTextResponse:
        return PlainTextResponse("")

    app.add_route("/raw", plain)

    @app.websocket("/ws")
    async def socket(websocket: WebSocket) -> None:
        await websocket.close()

    async def bare_asgi(scope: Scope, receive: Receive, send: Send) -> None:
        await PlainTextResponse("")(scope, receive, send)

    app.mount("/api/v1/files", bare_asgi)

    found = "\n".join(violations(app))
    paths = ("/api/v1/unguarded", "/admin-panel", "/api/v1/no-csrf", "/raw", "/ws", "/api/v1/files")
    for path in paths:
        assert path in found, f"{path} slipped past the check:\n{found}"


def test_role_guard_refuses_other_roles(settings: Settings) -> None:
    app = create_app(settings)

    @app.post("/api/v1/admin-only", dependencies=[Depends(verify_csrf)])
    def admin_only(_: Annotated[User, Depends(require_roles(Role.ADMIN))]) -> dict[str, bool]:
        return {"ok": True}

    with TestClient(app) as client:
        headers = sign_in(client, "viewer")
        denied = client.post("/api/v1/admin-only", headers=headers)
        assert denied.status_code == 403
        assert denied.headers["content-type"] == "application/problem+json"
        assert denied.json()["title"] == "Forbidden"

        headers = sign_in(client, "admin")
        assert client.post("/api/v1/admin-only", headers=headers).json() == {"ok": True}
