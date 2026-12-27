"""Service configuration for procurement-service."""

from pydantic import AliasChoices, Field

from nexus_common.config import BaseServiceSettings


class ServiceSettings(BaseServiceSettings):
    """Settings specific to procurement-service."""

    service_name: str = "procurement-service"
    database_url: str = Field(
        default="",
        validation_alias=AliasChoices("DATABASE_URL", "PROCUREMENT_DATABASE_URL"),
    )


def get_settings() -> ServiceSettings:
    """Load settings from environment variables."""
    return ServiceSettings()
