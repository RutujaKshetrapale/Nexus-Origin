"""Shared Pydantic v2 configuration base for NEXUS ORIGIN services."""

import re

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ALLOWED_AUTH_DISABLED_ENVS = frozenset({"local", "test"})
_PLACEHOLDER_RE = re.compile(r"<[^>]+>")


def contains_placeholder(value: str) -> bool:
    """Return True when a configuration string still holds a template placeholder."""
    return bool(value and _PLACEHOLDER_RE.search(value))


class BaseServiceSettings(BaseSettings):
    """Base configuration shared across microservices."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../../.env", "../../../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    service_name: str
    service_version: str = "0.1.0"
    environment: str = "local"
    log_level: str = "INFO"

    database_url: str = ""
    db_pool_size: int = Field(default=5, ge=1, le=50)
    db_max_overflow: int = Field(default=5, ge=0, le=50)
    allow_unconfigured_db_in_tests: bool = False

    auth_enabled: bool = True
    single_tenant_auth: bool = True
    entra_tenant_id: str = ""
    entra_api_audience: str = ""
    entra_issuer: str = ""
    entra_jwks_url: str = ""
    jwks_timeout_seconds: float = Field(default=5.0, ge=1.0, le=30.0)

    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:5173"])

    @model_validator(mode="after")
    def _validate_security_and_readiness_guards(self) -> "BaseServiceSettings":
        env = self.environment.strip().lower()

        if not self.auth_enabled and env not in ALLOWED_AUTH_DISABLED_ENVS:
            raise ValueError(
                "AUTH_ENABLED=false is permitted only when ENVIRONMENT is 'local' or 'test'."
            )

        if self.allow_unconfigured_db_in_tests and env != "test":
            raise ValueError(
                "allow_unconfigured_db_in_tests=true is permitted only when ENVIRONMENT is 'test'."
            )

        if self.auth_enabled:
            for field_name in (
                "entra_tenant_id",
                "entra_api_audience",
                "entra_issuer",
                "entra_jwks_url",
            ):
                val = getattr(self, field_name)
                if contains_placeholder(val):
                    raise ValueError(
                        f"Configuration field '{field_name}' contains an unresolved placeholder value."
                    )

            if not self.entra_tenant_id.strip() or not self.entra_api_audience.strip():
                raise ValueError(
                    "ENTRA_TENANT_ID and ENTRA_API_AUDIENCE are required when AUTH_ENABLED=true."
                )

        return self
