from __future__ import annotations

from fastapi.testclient import TestClient

from onebe_api import __version__


def test_health_is_public_and_reports_version(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "version": __version__}


def test_ready_without_database_is_ok(client: TestClient) -> None:
    assert client.get("/ready").status_code == 200
