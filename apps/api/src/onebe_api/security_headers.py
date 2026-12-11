"""ASGI middleware adding baseline HTTP security headers (E03-S06)."""

from __future__ import annotations

from starlette.types import ASGIApp, Message, Receive, Scope, Send

_BASELINE_HEADERS: tuple[tuple[bytes, bytes], ...] = (
    (b"x-content-type-options", b"nosniff"),
    (b"x-frame-options", b"DENY"),
    (b"referrer-policy", b"strict-origin-when-cross-origin"),
    (b"permissions-policy", b"camera=(), microphone=(), geolocation=()"),
)
_NO_STORE_PREFIXES = (
    "/api/v1/auth/",
    "/api/v1/users",
    "/api/v1/audit-logs",
    "/api/v1/settings/",
)


class SecurityHeadersMiddleware:
    """Attach security headers cleanly to every HTTP response without altering streaming."""

    def __init__(self, app: ASGIApp) -> None:
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return

        path = str(scope.get("path", ""))
        sensitive = path.startswith(_NO_STORE_PREFIXES)

        async def _send(message: Message) -> None:
            if message["type"] == "http.response.start":
                raw_headers = list(message.get("headers", []))
                present = {key.lower() for key, _val in raw_headers}
                for key, value in _BASELINE_HEADERS:
                    if key not in present:
                        raw_headers.append((key, value))
                if sensitive and b"cache-control" not in present:
                    raw_headers.append((b"cache-control", b"no-store"))
                message = {**message, "headers": raw_headers}
            await send(message)

        await self._app(scope, receive, _send)
