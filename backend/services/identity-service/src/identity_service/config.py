"""Service configuration for identity-service."""

from pydantic import AliasChoices, Field

from nexus_common.config import BaseServiceSettings


class ServiceSettings(BaseServiceSettings):
    """Settings specific to identity-service."""

    service_name: str = "identity-service"
    database_url: str = Field(
        default="",
        validation_alias=AliasChoices("DATABASE_URL", "IDENTITY_DATABASE_URL"),
    )


def get_settings() -> ServiceSettings:
    """Load settings from environment variables."""
    return ServiceSettings()
