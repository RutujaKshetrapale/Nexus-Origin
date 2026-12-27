"""FastAPI entrypoint for ai-orchestration-service."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from nexus_common.auth import (
    AuthenticatedPrincipal,
    create_auth_dependency,
    require_scopes,
)
from nexus_common.db import DatabaseManager
from nexus_common.errors import register_exception_handlers
from nexus_common.health import create_health_router
from nexus_common.logging import CorrelationIdMiddleware, configure_logging
from ai_orchestration_service.config import ServiceSettings, get_settings


def create_app(settings: ServiceSettings | None = None) -> FastAPI:
    """Create and configure the FastAPI application instance."""
    cfg = settings or get_settings()
    configure_logging(cfg.service_name, cfg.log_level)
    db_manager = DatabaseManager(
        database_url=cfg.database_url,
        pool_size=cfg.db_pool_size,
        max_overflow=cfg.db_max_overflow,
    )

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        try:
            yield
        finally:
            await db_manager.dispose()

    app = FastAPI(
        title="NEXUS ORIGIN - ai-orchestration-service",
        description="Supply Chain Copilot, agent runs, and human-in-the-loop proposals",
        version=cfg.service_version,
        lifespan=lifespan,
    )
    app.state.settings = cfg
    app.state.db_manager = db_manager

    app.add_middleware(CorrelationIdMiddleware)
    if cfg.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=cfg.cors_origins,
            allow_credentials=False,
            allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
            allow_headers=["Authorization", "Content-Type", "X-Correlation-ID"],
        )

    register_exception_handlers(app)
    app.include_router(
        create_health_router(
            cfg.service_name,
            db_manager,
            require_database=not cfg.allow_unconfigured_db_in_tests,
        )
    )

    get_principal = create_auth_dependency(
        auth_enabled=cfg.auth_enabled,
        tenant_id=cfg.entra_tenant_id,
        audience=cfg.entra_api_audience,
        environment=cfg.environment,
        issuer=cfg.entra_issuer,
        jwks_url=cfg.entra_jwks_url,
        single_tenant=cfg.single_tenant_auth,
        jwks_timeout_seconds=cfg.jwks_timeout_seconds,
    )

    @app.get("/api/v1/ai/status", tags=["Service"])
    async def service_status(
        principal: AuthenticatedPrincipal = Depends(
            require_scopes(get_principal, "access_as_user")
        ),
    ) -> dict[str, object]:
        return {
            "service": cfg.service_name,
            "version": cfg.service_version,
            "environment": cfg.environment,
            "subject": principal.entra_oid,
        }

    return app


app = create_app()
