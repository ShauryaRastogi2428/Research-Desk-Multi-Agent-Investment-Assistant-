from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import app


def test_settings_parses_comma_separated_cors_origins() -> None:
    settings = Settings(cors_origins="http://localhost:3000, https://example.com")
    assert settings.cors_origins == ["http://localhost:3000", "https://example.com"]


def test_liveness_endpoint() -> None:
    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["app_name"] == "The Research Desk"
    assert "timestamp" in payload


def test_readiness_endpoint_all_healthy() -> None:
    with (
        patch(
            "app.api.routes.health.check_postgres_health",
            new=AsyncMock(return_value=(True, True, "Connected (pgvector enabled)")),
        ),
        patch(
            "app.api.routes.health.check_redis_health",
            new=AsyncMock(return_value=(True, "Connected")),
        ),
        TestClient(app) as client,
    ):
        response = client.get("/api/health")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["services"]["database"]["status"] == "ok"
    assert payload["services"]["database"]["pgvector_enabled"] is True
    assert payload["services"]["redis"]["status"] == "ok"


def test_readiness_endpoint_degraded_when_db_unavailable() -> None:
    with (
        patch(
            "app.api.routes.health.check_postgres_health",
            new=AsyncMock(return_value=(False, False, "PostgreSQL connection failed")),
        ),
        patch(
            "app.api.routes.health.check_redis_health",
            new=AsyncMock(return_value=(True, "Connected")),
        ),
        TestClient(app) as client,
    ):
        response = client.get("/api/health")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "degraded"
    assert payload["services"]["database"]["status"] == "unavailable"
    assert payload["services"]["redis"]["status"] == "ok"
