"""Every /api route must declare its roles or be explicitly public (PRD §3, §12; ADR 0008)."""

from __future__ import annotations

from collections.abc import Iterable, Iterator

from fastapi.dependencies.models import Dependant
from fastapi.routing import APIRoute
from starlette.routing import BaseRoute

from onebe_api.config import Settings
from onebe_api.csrf import verify_csrf
from onebe_api.main import create_app


def _api_routes(routes: Iterable[BaseRoute]) -> Iterator[APIRoute]:
    """Walk the route tree. FastAPI >= 0.16x wraps included routers; descend into them."""
    for route in routes:
        if isinstance(route, APIRoute):
            if route.path.startswith("/api/"):
                yield route
            continue
        nested = getattr(route, "original_router", None) or getattr(route, "app", None)
        if nested is not None and hasattr(nested, "routes"):
            yield from _api_routes(nested.routes)


def _calls(dependant: Dependant) -> list[object]:
    found: list[object] = [dependant.call]
    for sub in dependant.dependencies:
        found += _calls(sub)
    return found


def _collect(settings: Settings) -> list[APIRoute]:
    app = create_app(settings)
    routes = list(_api_routes(app.routes))
    documented = {p for p in app.openapi()["paths"] if p.startswith("/api/")}
    # Guard against the walker silently missing routes after a framework change.
    assert {r.path for r in routes} == documented
    return routes


def test_every_api_route_is_guarded(settings: Settings) -> None:
    routes = _collect(settings)
    assert routes, "no /api routes found"
    for route in routes:
        calls = _calls(route.dependant)
        guarded = any(getattr(c, "onebe_allowed_roles", None) for c in calls)
        public = any(getattr(c, "onebe_public", False) for c in calls)
        assert guarded or public, f"{route.methods} {route.path} has no role guard"
        assert not (guarded and public), f"{route.path} is both public and guarded"


def test_unsafe_authenticated_routes_check_csrf(settings: Settings) -> None:
    for route in _collect(settings):
        calls = _calls(route.dependant)
        unsafe = bool((route.methods or set()) - {"GET", "HEAD", "OPTIONS"})
        public = any(getattr(c, "onebe_public", False) for c in calls)
        if unsafe and not public:
            assert verify_csrf in calls, f"{route.methods} {route.path} lacks CSRF protection"
