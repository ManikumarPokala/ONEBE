from __future__ import annotations

from fastapi.testclient import TestClient

from onebe_api import __version__
from onebe_api.config import Settings
from onebe_api.main import create_app


def test_health_is_public_and_reports_version(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "version": __version__}


def test_ready_without_database_is_ok(client: TestClient) -> None:
    assert client.get("/ready").status_code == 200


def test_wrong_method_is_a_problem_with_its_real_title(client: TestClient) -> None:
    response = client.delete("/health")
    assert response.status_code == 405
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json()["title"] == "Method Not Allowed"
    assert "allow" in response.headers


def test_unhandled_errors_are_problems_without_internals(settings: Settings) -> None:
    app = create_app(settings)

    @app.get("/boom")
    def boom() -> None:
        raise RuntimeError("secret internals")

    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.get("/boom")
    assert response.status_code == 500
    assert response.headers["content-type"] == "application/problem+json"
    assert "secret internals" not in response.text
    assert "RuntimeError" not in response.text
