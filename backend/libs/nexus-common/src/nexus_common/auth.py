"""Microsoft Entra ID OAuth 2.0 / OIDC JWT validation and authorization helpers."""

import asyncio
from collections.abc import Callable, Coroutine
import logging
from typing import Any

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import jwt
from jwt import PyJWKClient
from pydantic import BaseModel

from nexus_common.config import ALLOWED_AUTH_DISABLED_ENVS, contains_placeholder

logger = logging.getLogger(__name__)
_bearer_scheme = HTTPBearer(auto_error=False)


class AuthenticatedPrincipal(BaseModel):
    """Verified Entra ID caller claims."""

    subject: str
    entra_oid: str
    entra_tid: str
    scopes: list[str] = []
    roles: list[str] = []
    preferred_username: str | None = None


class EntraAuthValidator:
    """Validates Microsoft Entra ID v2.0 RS256 access tokens via JWKS."""

    def __init__(
        self,
        *,
        tenant_id: str,
        audience: str,
        issuer: str | None = None,
        jwks_url: str | None = None,
        jwks_client: Any | None = None,
        single_tenant: bool = True,
        jwks_timeout_seconds: float = 5.0,
    ) -> None:
        if not tenant_id or contains_placeholder(tenant_id):
            raise ValueError("A valid non-placeholder Entra tenant_id is required.")
        if not audience or contains_placeholder(audience):
            raise ValueError("A valid non-placeholder Entra audience is required.")
        if issuer and contains_placeholder(issuer):
            raise ValueError("Entra issuer contains an unresolved placeholder.")
        if jwks_url and contains_placeholder(jwks_url):
            raise ValueError("Entra jwks_url contains an unresolved placeholder.")

        self._tenant_id = tenant_id
        self._audience = audience
        self._single_tenant = single_tenant
        self._issuer = issuer or f"https://login.microsoftonline.com/{tenant_id}/v2.0"
        resolved_jwks_url = (
            jwks_url
            or f"https://login.microsoftonline.com/{tenant_id}/discovery/v2.0/keys"
        )
        self._jwks_client = jwks_client or PyJWKClient(
            resolved_jwks_url,
            cache_keys=True,
            cache_jwk_set=True,
            lifespan=300,
            timeout=jwks_timeout_seconds,
        )

    def validate_token(self, token: str) -> AuthenticatedPrincipal:
        """Verify token signature, issuer, audience, timestamps, and required claims."""
        signing_key = self._jwks_client.get_signing_key_from_jwt(token)
        claims = jwt.decode(
            token,
            signing_key.key,
            algorithms=["RS256"],
            audience=self._audience,
            issuer=self._issuer,
            options={"require": ["exp", "nbf", "sub", "iss", "aud", "oid", "tid"]},
        )

        token_tid = str(claims["tid"])
        if self._single_tenant and token_tid != self._tenant_id:
            raise jwt.InvalidTokenError("Token tenant ID does not match configured tenant.")

        raw_scopes = claims.get("scp", "")
        if isinstance(raw_scopes, str):
            scopes = raw_scopes.split()
        elif isinstance(raw_scopes, list):
            scopes = [str(s) for s in raw_scopes]
        else:
            scopes = []

        raw_roles = claims.get("roles", [])
        roles = [str(r) for r in raw_roles] if isinstance(raw_roles, list) else []

        return AuthenticatedPrincipal(
            subject=str(claims["sub"]),
            entra_oid=str(claims["oid"]),
            entra_tid=token_tid,
            scopes=scopes,
            roles=roles,
            preferred_username=claims.get("preferred_username"),
        )

    async def validate_token_async(self, token: str) -> AuthenticatedPrincipal:
        """Offload JWKS retrieval and signature verification to a worker thread."""
        return await asyncio.to_thread(self.validate_token, token)


def create_auth_dependency(
    *,
    auth_enabled: bool,
    tenant_id: str,
    audience: str,
    environment: str = "local",
    issuer: str | None = None,
    jwks_url: str | None = None,
    single_tenant: bool = True,
    jwks_timeout_seconds: float = 5.0,
) -> Callable[..., Coroutine[Any, Any, AuthenticatedPrincipal]]:
    """Build a FastAPI dependency that validates Entra ID Bearer tokens."""
    env = environment.strip().lower()
    if not auth_enabled and env not in ALLOWED_AUTH_DISABLED_ENVS:
        raise RuntimeError(
            "AUTH_ENABLED=false is prohibited outside local/test environments."
        )

    validator = (
        EntraAuthValidator(
            tenant_id=tenant_id,
            audience=audience,
            issuer=issuer or None,
            jwks_url=jwks_url or None,
            single_tenant=single_tenant,
            jwks_timeout_seconds=jwks_timeout_seconds,
        )
        if auth_enabled and tenant_id and audience
        else None
    )

    async def get_current_principal(
        credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    ) -> AuthenticatedPrincipal:
        if not auth_enabled:
            return AuthenticatedPrincipal(
                subject="local-dev-disabled-auth",
                entra_oid="00000000-0000-0000-0000-000000000000",
                entra_tid="00000000-0000-0000-0000-000000000000",
                scopes=["access_as_user"],
                roles=["Nexus.LocalDev"],
            )

        if validator is None:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Authentication service is not configured.",
            )

        if credentials is None or not credentials.credentials:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication required.",
                headers={"WWW-Authenticate": "Bearer"},
            )

        try:
            return await validator.validate_token_async(credentials.credentials)
        except jwt.PyJWKClientConnectionError as exc:
            logger.error("Entra ID JWKS endpoint unreachable: %s", type(exc).__name__)
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Authentication provider temporarily unavailable.",
            ) from exc
        except jwt.PyJWTError as exc:
            logger.warning("Entra ID token validation failed: %s", type(exc).__name__)
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired authentication token.",
                headers={"WWW-Authenticate": "Bearer"},
            ) from exc

    return get_current_principal


def require_scopes(
    auth_dependency: Callable[..., Coroutine[Any, Any, AuthenticatedPrincipal]],
    *required_scopes: str,
) -> Callable[..., Coroutine[Any, Any, AuthenticatedPrincipal]]:
    """Enforce that the authenticated principal holds all required delegated scopes."""

    async def _enforce_scopes(
        principal: AuthenticatedPrincipal = Depends(auth_dependency),
    ) -> AuthenticatedPrincipal:
        missing = [scope for scope in required_scopes if scope not in principal.scopes]
        if missing:
            logger.warning("Authorization denied due to missing delegated scopes")
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions.",
            )
        return principal

    return _enforce_scopes


def require_roles(
    auth_dependency: Callable[..., Coroutine[Any, Any, AuthenticatedPrincipal]],
    *required_roles: str,
    require_all: bool = False,
) -> Callable[..., Coroutine[Any, Any, AuthenticatedPrincipal]]:
    """Enforce that the authenticated principal holds required application roles."""

    async def _enforce_roles(
        principal: AuthenticatedPrincipal = Depends(auth_dependency),
    ) -> AuthenticatedPrincipal:
        if not required_roles:
            return principal

        if require_all:
            authorized = all(role in principal.roles for role in required_roles)
        else:
            authorized = any(role in principal.roles for role in required_roles)

        if not authorized:
            logger.warning("Authorization denied due to missing application role")
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient role permissions.",
            )
        return principal

    return _enforce_roles
