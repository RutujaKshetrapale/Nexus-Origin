"""Cross-cutting infrastructure utilities for NEXUS ORIGIN services."""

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
from nexus_common.logging import CorrelationIdMiddleware, configure_logging

__all__ = [
    "AppError",
    "AuthenticatedPrincipal",
    "BaseServiceSettings",
    "CorrelationIdMiddleware",
    "DatabaseManager",
    "EntraAuthValidator",
    "configure_logging",
    "create_auth_dependency",
    "create_health_router",
    "register_exception_handlers",
    "require_roles",
    "require_scopes",
]
