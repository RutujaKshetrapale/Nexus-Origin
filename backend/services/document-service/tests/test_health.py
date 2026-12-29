"""Baseline health, readiness, and auth tests for document-service."""

from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from document_service.config import ServiceSettings
from document_service.main import create_app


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
    assert live.json() == {"status": "live", "service": "document-service"}

    ready = client.get("/health/ready")
    assert ready.status_code == 503
    assert ready.json()["status"] == "not_ready"
    assert ready.json()["checks"]["database"] == "not_configured"


def test_readiness_with_test_override_returns_200() -> None:
    app = create_app(
        ServiceSettings(
            _env_file=None,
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
            _env_file=None,
            auth_enabled=True,
            entra_tenant_id="test-tenant",
            entra_api_audience="api://nexus-test",
            database_url="",
        )
    )
    client = TestClient(app)

    resp = client.get("/api/v1/documents/status")
    assert resp.status_code == 401


def test_default_create_app_in_explicit_test_env_without_dotenv(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("ENVIRONMENT", "test")
    monkeypatch.setenv("AUTH_ENABLED", "false")
    for var in (
        "DATABASE_URL",
        "DOCUMENT_DATABASE_URL",
        "AZURE_STORAGE_CONNECTION_STRING",
        "DOCUMENT_STORAGE_CONNECTION_STRING",
        "ENTRA_TENANT_ID",
        "ENTRA_API_AUDIENCE",
        "ENTRA_ISSUER",
        "ENTRA_JWKS_URL",
        "ALLOW_UNCONFIGURED_DB_IN_TESTS",
    ):
        monkeypatch.delenv(var, raising=False)

    app = create_app()
    client = TestClient(app)

    live = client.get("/health/live")
    assert live.status_code == 200
    assert live.json() == {"status": "live", "service": "document-service"}

    status_resp = client.get("/api/v1/documents/status")
    assert status_resp.status_code == 200
    assert status_resp.json()["environment"] == "test"
    assert status_resp.json()["subject"] == "00000000-0000-0000-0000-000000000000"


def test_auth_disabled_allowed_in_local_and_test() -> None:
    for env in ("local", "test"):
        settings = ServiceSettings(
            _env_file=None,
            environment=env,
            auth_enabled=False,
        )
        assert settings.auth_enabled is False


def test_production_rejects_disabled_auth() -> None:
    for env in ("production", "staging"):
        with pytest.raises(ValueError, match="AUTH_ENABLED=false"):
            ServiceSettings(_env_file=None, environment=env, auth_enabled=False)


def test_auth_enabled_rejects_missing_or_placeholder_entra_config() -> None:
    with pytest.raises(ValueError, match="ENTRA_TENANT_ID and ENTRA_API_AUDIENCE"):
        ServiceSettings(
            _env_file=None,
            environment="test",
            auth_enabled=True,
            entra_tenant_id="",
            entra_api_audience="",
        )

    with pytest.raises(ValueError, match="placeholder"):
        ServiceSettings(
            _env_file=None,
            environment="test",
            auth_enabled=True,
            entra_tenant_id="<your-entra-tenant-id>",
            entra_api_audience="api://nexus-test",
        )
