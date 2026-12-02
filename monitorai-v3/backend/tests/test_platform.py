from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from app.config import ConfigurationError, Settings, validate_v3_database_url
from app.main import create_app


def test_health_without_database():
    with TestClient(create_app(Settings(database_url=None, frontend_dist=None))) as client:
        live = client.get("/health/live", headers={"X-Request-ID": "request-12345"})
        assert live.status_code == 200
        assert live.json()["status"] == "alive"
        assert live.headers["X-Request-ID"] == "request-12345"
        ready = client.get("/health/ready")
        assert ready.status_code == 503
        assert ready.json()["checks"]["database"] == "not_configured"


def test_system_route_and_problem_response():
    with TestClient(create_app(Settings(database_url=None, frontend_dist=None))) as client:
        assert client.get("/api/v3/system/info").json()["capabilities"]["identity"] is False
        response = client.get("/api/v3/missing", headers={"X-Request-ID": "?"})
        assert response.status_code == 404
        assert response.headers["content-type"] == "application/problem+json"
        correlation_id = response.json()["correlation_id"]
        UUID(correlation_id)
        assert response.headers.get_list("X-Request-ID") == [correlation_id]


def test_environment_ignores_legacy_database_url(monkeypatch):
    monkeypatch.delenv("MONITORAI_V3_DATABASE_URL", raising=False)
    monkeypatch.setenv("DATABASE_URL", "postgresql://localhost/monitorai")
    assert Settings.from_environment().database_url is None


def test_web_fails_closed_when_required_identity_is_missing():
    settings = Settings(database_url=None, frontend_dist=None, require_identity=True)
    with pytest.raises(ConfigurationError, match="Configure Microsoft Entra ID"):
        create_app(settings)


@pytest.mark.parametrize("name", ["monitorai", "monitorai_v2", "other_v3"])
def test_database_guard_rejects_non_v3_name(name):
    with pytest.raises(ConfigurationError):
        validate_v3_database_url(f"postgresql://localhost/{name}")


def test_database_guard_normalizes_driver():
    assert validate_v3_database_url("postgresql://localhost/monitorai_v3_dev") == (
        "postgresql+asyncpg://localhost/monitorai_v3_dev"
    )


def test_database_guard_rejects_destination_override():
    with pytest.raises(ConfigurationError):
        validate_v3_database_url("postgresql://localhost/monitorai_v3_dev?database=monitorai")
