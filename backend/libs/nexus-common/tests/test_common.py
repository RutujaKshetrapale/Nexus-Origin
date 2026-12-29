"""Comprehensive unit tests for nexus_common security, readiness, and logging."""

from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
import uuid

from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
import jwt
import pytest

from nexus_common.auth import (
    AuthenticatedPrincipal,
    EntraAuthValidator,
    create_auth_dependency,
    require_roles,
    require_scopes,
)
from nexus_common.config import BaseServiceSettings
from nexus_common.db import DatabaseManager
from nexus_common.errors import AppError, register_exception_handlers
from nexus_common.health import create_health_router
from nexus_common.logging import (
    CORRELATION_ID_HEADER,
    CorrelationIdMiddleware,
    normalize_correlation_id,
)

_PRIVATE_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
_PUBLIC_KEY = _PRIVATE_KEY.public_key()


def _issue_token(**overrides: object) -> str:
    now = datetime.now(tz=UTC)
    claims: dict[str, object] = {
        "sub": "user-sub",
        "oid": "user-oid",
        "tid": "tenant-123",
        "iss": "https://login.microsoftonline.com/tenant-123/v2.0",
        "aud": "api://nexus-api",
        "scp": "access_as_user",
        "roles": ["Nexus.Buyer"],
        "nbf": now - timedelta(seconds=10),
        "exp": now + timedelta(minutes=5),
    }
    claims.update(overrides)
    return jwt.encode(claims, _PRIVATE_KEY, algorithm="RS256")


def test_auth_disabled_rejected_outside_local_and_test() -> None:
    for env in ("staging", "production", "prod", "uat"):
        with pytest.raises(ValueError, match="AUTH_ENABLED=false"):
            BaseServiceSettings(
                _env_file=None,
                service_name="svc",
                environment=env,
                auth_enabled=False,
            )

        with pytest.raises(RuntimeError, match="AUTH_ENABLED=false"):
            create_auth_dependency(
                auth_enabled=False,
                tenant_id="",
                audience="",
                environment=env,
            )


def test_auth_disabled_allowed_in_local_and_test() -> None:
    for env in ("local", "test"):
        settings = BaseServiceSettings(
            _env_file=None,
            service_name="svc",
            environment=env,
            auth_enabled=False,
            entra_tenant_id="",
            entra_api_audience="",
        )
        assert settings.auth_enabled is False

        app = FastAPI()
        get_principal = create_auth_dependency(
            auth_enabled=False,
            tenant_id="",
            audience="",
            environment=env,
        )

        @app.get("/me")
        async def me(
            principal: AuthenticatedPrincipal = Depends(
                require_scopes(get_principal, "access_as_user")
            ),
        ) -> dict[str, str]:
            return {"oid": principal.entra_oid}

        client = TestClient(app)
        resp = client.get("/me")
        assert resp.status_code == 200
        assert resp.json()["oid"] == "00000000-0000-0000-0000-000000000000"


def test_empty_entra_config_rejected_when_auth_enabled() -> None:
    for env in ("local", "test", "staging", "production"):
        with pytest.raises(ValueError, match="ENTRA_TENANT_ID and ENTRA_API_AUDIENCE"):
            BaseServiceSettings(
                _env_file=None,
                service_name="svc",
                environment=env,
                auth_enabled=True,
                entra_tenant_id="",
                entra_api_audience="",
            )

        with pytest.raises(ValueError, match="ENTRA_TENANT_ID and ENTRA_API_AUDIENCE"):
            BaseServiceSettings(
                _env_file=None,
                service_name="svc",
                environment=env,
                auth_enabled=True,
                entra_tenant_id="tenant-123",
                entra_api_audience="   ",
            )

    with pytest.raises(ValueError, match="tenant_id"):
        create_auth_dependency(
            auth_enabled=True,
            tenant_id="",
            audience="api://nexus-api",
            environment="local",
        )


def test_placeholder_config_rejected() -> None:
    with pytest.raises(ValueError, match="placeholder"):
        BaseServiceSettings(
            _env_file=None,
            service_name="svc",
            auth_enabled=True,
            entra_tenant_id="<your-entra-tenant-id>",
            entra_api_audience="api://nexus-api",
        )

    with pytest.raises(ValueError, match="placeholder"):
        BaseServiceSettings(
            _env_file=None,
            service_name="svc",
            auth_enabled=True,
            entra_tenant_id="tenant-123",
            entra_api_audience="api://<your-api-app-client-id>",
        )

    with pytest.raises(ValueError, match="placeholder"):
        EntraAuthValidator(
            tenant_id="<your-entra-tenant-id>",
            audience="api://nexus-api",
        )


def test_valid_entra_config_accepted() -> None:
    settings = BaseServiceSettings(
        _env_file=None,
        service_name="svc",
        environment="local",
        auth_enabled=True,
        entra_tenant_id="11111111-1111-1111-1111-111111111111",
        entra_api_audience="api://22222222-2222-2222-2222-222222222222",
    )
    assert settings.auth_enabled is True
    assert settings.entra_tenant_id == "11111111-1111-1111-1111-111111111111"


def test_readiness_returns_503_when_missing_or_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Missing DB returns 503 by default
    app_missing = FastAPI()
    db_missing = DatabaseManager(database_url="")
    app_missing.include_router(create_health_router("test-service", db_missing))
    client_missing = TestClient(app_missing)

    resp_missing = client_missing.get("/health/ready")
    assert resp_missing.status_code == 503
    assert resp_missing.json()["checks"]["database"] == "not_configured"

    # Unavailable configured DB returns 503
    app_down = FastAPI()
    db_down = DatabaseManager(database_url="")
    monkeypatch.setattr(DatabaseManager, "is_configured", property(lambda _self: True))

    async def _fail_health(_self: DatabaseManager) -> bool:
        return False

    monkeypatch.setattr(db_down, "check_health", lambda: _fail_health(db_down))
    app_down.include_router(create_health_router("test-service", db_down))
    client_down = TestClient(app_down)

    resp_down = client_down.get("/health/ready")
    assert resp_down.status_code == 503
    assert resp_down.json()["checks"]["database"] == "down"


def test_allow_unconfigured_db_override_restricted_to_test() -> None:
    with pytest.raises(ValueError, match="ENVIRONMENT is 'test'"):
        BaseServiceSettings(
            _env_file=None,
            service_name="svc",
            environment="production",
            auth_enabled=True,
            allow_unconfigured_db_in_tests=True,
            entra_tenant_id="tenant-123",
            entra_api_audience="api://nexus-api",
        )


def test_entra_validator_token_edge_cases() -> None:
    fake_jwks = SimpleNamespace(
        get_signing_key_from_jwt=lambda _token: SimpleNamespace(key=_PUBLIC_KEY)
    )
    validator = EntraAuthValidator(
        tenant_id="tenant-123",
        audience="api://nexus-api",
        jwks_client=fake_jwks,
    )

    # Valid token
    principal = validator.validate_token(_issue_token())
    assert principal.entra_oid == "user-oid"
    assert principal.entra_tid == "tenant-123"
    assert principal.scopes == ["access_as_user"]
    assert principal.roles == ["Nexus.Buyer"]

    # Expired token
    now = datetime.now(tz=UTC)
    with pytest.raises(jwt.ExpiredSignatureError):
        validator.validate_token(
            _issue_token(
                nbf=now - timedelta(minutes=10),
                exp=now - timedelta(minutes=1),
            )
        )

    # Invalid issuer
    with pytest.raises(jwt.InvalidIssuerError):
        validator.validate_token(
            _issue_token(iss="https://login.microsoftonline.com/other/v2.0")
        )

    # Invalid audience
    with pytest.raises(jwt.InvalidAudienceError):
        validator.validate_token(_issue_token(aud="api://wrong-api"))

    # Invalid tenant ID (single-tenant enforcement)
    with pytest.raises(jwt.InvalidTokenError, match="tenant ID"):
        validator.validate_token(_issue_token(tid="other-tenant"))

    # Missing required oid or tid claim
    now = datetime.now(tz=UTC)
    token_missing_oid = jwt.encode(
        {
            "sub": "user-sub",
            "tid": "tenant-123",
            "iss": "https://login.microsoftonline.com/tenant-123/v2.0",
            "aud": "api://nexus-api",
            "nbf": now - timedelta(seconds=10),
            "exp": now + timedelta(minutes=5),
        },
        _PRIVATE_KEY,
        algorithm="RS256",
    )
    with pytest.raises(jwt.MissingRequiredClaimError):
        validator.validate_token(token_missing_oid)

    token_missing_tid = jwt.encode(
        {
            "sub": "user-sub",
            "oid": "user-oid",
            "iss": "https://login.microsoftonline.com/tenant-123/v2.0",
            "aud": "api://nexus-api",
            "nbf": now - timedelta(seconds=10),
            "exp": now + timedelta(minutes=5),
        },
        _PRIVATE_KEY,
        algorithm="RS256",
    )
    with pytest.raises(jwt.MissingRequiredClaimError):
        validator.validate_token(token_missing_tid)


def test_authenticated_route_scopes_roles_and_generic_401(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        jwt.PyJWKClient,
        "get_signing_key_from_jwt",
        lambda _self, _token: SimpleNamespace(key=_PUBLIC_KEY),
    )

    app = FastAPI()
    get_principal = create_auth_dependency(
        auth_enabled=True,
        tenant_id="tenant-123",
        audience="api://nexus-api",
        environment="production",
    )

    @app.get("/scoped")
    async def scoped(
        principal: AuthenticatedPrincipal = Depends(
            require_scopes(get_principal, "access_as_user")
        ),
    ) -> dict[str, str]:
        return {"oid": principal.entra_oid}

    @app.get("/admin")
    async def admin(
        principal: AuthenticatedPrincipal = Depends(
            require_roles(get_principal, "Nexus.PlatformAdmin")
        ),
    ) -> dict[str, str]:
        return {"oid": principal.entra_oid}

    client = TestClient(app)

    # Valid token passes scope check, fails role check (403)
    valid_headers = {"Authorization": f"Bearer {_issue_token()}"}
    assert client.get("/scoped", headers=valid_headers).status_code == 200
    assert client.get("/admin", headers=valid_headers).status_code == 403

    # Token missing required scope fails scope check (403)
    no_scope_headers = {"Authorization": f"Bearer {_issue_token(scp='other_scope')}"}
    assert client.get("/scoped", headers=no_scope_headers).status_code == 403

    # Token with admin role passes role check (200)
    admin_headers = {
        "Authorization": f"Bearer {_issue_token(roles=['Nexus.PlatformAdmin'])}"
    }
    assert client.get("/admin", headers=admin_headers).status_code == 200

    # Invalid token returns generic 401 without leaking PyJWT error internals
    bad_resp = client.get("/scoped", headers={"Authorization": "Bearer not-a-jwt"})
    assert bad_resp.status_code == 401
    assert bad_resp.json()["detail"] == "Invalid or expired authentication token."

    # Expired token returns 401
    now = datetime.now(tz=UTC)
    expired_token = _issue_token(
        nbf=now - timedelta(minutes=10),
        exp=now - timedelta(minutes=1),
    )
    expired_resp = client.get(
        "/scoped", headers={"Authorization": f"Bearer {expired_token}"}
    )
    assert expired_resp.status_code == 401
    assert expired_resp.json()["detail"] == "Invalid or expired authentication token."

    # Invalid issuer returns 401
    bad_iss_token = _issue_token(
        iss="https://login.microsoftonline.com/wrong-tenant/v2.0"
    )
    bad_iss_resp = client.get(
        "/scoped", headers={"Authorization": f"Bearer {bad_iss_token}"}
    )
    assert bad_iss_resp.status_code == 401

    # Invalid audience returns 401
    bad_aud_token = _issue_token(aud="api://wrong-audience")
    bad_aud_resp = client.get(
        "/scoped", headers={"Authorization": f"Bearer {bad_aud_token}"}
    )
    assert bad_aud_resp.status_code == 401

    # Unknown signing key (PyJWKClientError, non-connection) returns 401, not 503
    def _raise_missing_key(_self: jwt.PyJWKClient, _token: str) -> object:
        raise jwt.PyJWKClientError('Unable to find a signing key that matches: "kid-x"')

    monkeypatch.setattr(jwt.PyJWKClient, "get_signing_key_from_jwt", _raise_missing_key)
    missing_key_resp = client.get("/scoped", headers=valid_headers)
    assert missing_key_resp.status_code == 401
    assert (
        missing_key_resp.json()["detail"]
        == "Invalid or expired authentication token."
    )


def test_jwks_connectivity_failure_returns_503(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def _raise_connection_error(_self: jwt.PyJWKClient, _token: str) -> object:
        raise jwt.PyJWKClientConnectionError("timed out connecting to login.microsoftonline.com")

    monkeypatch.setattr(
        jwt.PyJWKClient, "get_signing_key_from_jwt", _raise_connection_error
    )

    app = FastAPI()
    get_principal = create_auth_dependency(
        auth_enabled=True,
        tenant_id="tenant-123",
        audience="api://nexus-api",
        environment="production",
    )

    @app.get("/protected")
    async def protected(
        principal: AuthenticatedPrincipal = Depends(get_principal),
    ) -> dict[str, str]:
        return {"oid": principal.entra_oid}

    client = TestClient(app)
    resp = client.get(
        "/protected", headers={"Authorization": f"Bearer {_issue_token()}"}
    )
    assert resp.status_code == 503
    assert resp.json()["detail"] == "Authentication provider temporarily unavailable."
    assert "login.microsoftonline.com" not in resp.text


def test_correlation_id_validation_and_problem_details() -> None:
    assert normalize_correlation_id("trace-123_abc.1") == "trace-123_abc.1"

    invalid_replaced = normalize_correlation_id("bad\nheader value")
    uuid.UUID(invalid_replaced)

    too_long_replaced = normalize_correlation_id("a" * 65)
    uuid.UUID(too_long_replaced)

    app = FastAPI()
    app.add_middleware(CorrelationIdMiddleware)
    register_exception_handlers(app)

    @app.get("/boom")
    async def boom() -> None:
        raise AppError(title="Bad Input", detail="Invalid ID", status_code=400)

    client = TestClient(app)
    valid_resp = client.get("/boom", headers={CORRELATION_ID_HEADER: "cid-123"})
    assert valid_resp.status_code == 400
    assert valid_resp.headers[CORRELATION_ID_HEADER] == "cid-123"
    assert valid_resp.headers["content-type"].startswith("application/problem+json")

    invalid_resp = client.get("/boom", headers={CORRELATION_ID_HEADER: "bad value!"})
    assert invalid_resp.headers[CORRELATION_ID_HEADER] != "bad value!"
    uuid.UUID(invalid_resp.headers[CORRELATION_ID_HEADER])


def test_base_settings_env_isolation_and_test_auth_policy(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.chdir(tmp_path)
    for var in (
        "ENVIRONMENT",
        "AUTH_ENABLED",
        "ENTRA_TENANT_ID",
        "ENTRA_API_AUDIENCE",
        "ENTRA_ISSUER",
        "ENTRA_JWKS_URL",
        "DATABASE_URL",
    ):
        monkeypatch.delenv(var, raising=False)

    monkeypatch.setenv("ENVIRONMENT", "test")
    with pytest.raises(ValueError, match="ENTRA_TENANT_ID and ENTRA_API_AUDIENCE"):
        BaseServiceSettings(service_name="svc")

    monkeypatch.setenv("AUTH_ENABLED", "false")
    settings = BaseServiceSettings(service_name="svc")
    assert settings.environment == "test"
    assert settings.auth_enabled is False
