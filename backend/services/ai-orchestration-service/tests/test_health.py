"""Baseline health, readiness, and auth tests for ai-orchestration-service."""

from fastapi.testclient import TestClient
import pytest

from ai_orchestration_service.config import ServiceSettings
from ai_orchestration_service.main import create_app


def test_liveness_and_unconfigured_readiness_returns_503() -> None:
    app = create_app(
        ServiceSettings(
            _env_file=None,
            auth_enabled=True,
            entra_tenant_id="test-tenant",
            entra_api_audience="api://nexus-test",
            database_url="",
        )
    )
    client = TestClient(app)

    live = client.get("/health/live")
    assert live.status_code == 200
    assert live.json() == {"status": "live", "service": "ai-orchestration-service"}

    ready = client.get("/health/ready")
    assert ready.status_code == 503
    assert ready.json()["status"] == "not_ready"
    assert ready.json()["checks"]["database"] == "not_configured"


def test_readiness_with_test_override_returns_200() -> None:
    app = create_app(
        ServiceSettings(
            environment="test",
            allow_unconfigured_db_in_tests=True,
            auth_enabled=False,
            database_url="",
        )
    )
    client = TestClient(app)

    ready = client.get("/health/ready")
    assert ready.status_code == 200
    assert ready.json()["status"] == "ready"
    assert ready.json()["checks"]["database"] == "skipped_in_test"


def test_protected_endpoint_requires_bearer_token() -> None:
    app = create_app(
        ServiceSettings(
            auth_enabled=True,
            entra_tenant_id="test-tenant",
            entra_api_audience="api://nexus-test",
            database_url="",
        )
    )
    client = TestClient(app)

    resp = client.get("/api/v1/ai/status")
    assert resp.status_code == 401


def test_production_rejects_disabled_auth() -> None:
    with pytest.raises(ValueError, match="AUTH_ENABLED=false"):
        ServiceSettings(environment="production", auth_enabled=False)
