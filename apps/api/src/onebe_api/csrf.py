"""Double-submit CSRF protection for authenticated unsafe requests (ADR 0008)."""

from __future__ import annotations

import secrets

from fastapi import HTTPException, Request, status

CSRF_COOKIE = "onebe_csrf"
CSRF_HEADER = "X-CSRF-Token"


def new_token() -> str:
    return secrets.token_urlsafe(32)


def verify_csrf(request: Request) -> None:
    if request.method in {"GET", "HEAD", "OPTIONS"}:
        return
    cookie = request.cookies.get(CSRF_COOKIE)
    header = request.headers.get(CSRF_HEADER)
    # Compare bytes: compare_digest raises TypeError on non-ASCII str, which would be a 500.
    if not cookie or not header or not secrets.compare_digest(cookie.encode(), header.encode()):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Missing or invalid CSRF token")
