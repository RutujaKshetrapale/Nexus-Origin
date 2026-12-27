"""Service configuration for inventory-service."""

from pydantic import AliasChoices, Field

from nexus_common.config import BaseServiceSettings


class ServiceSettings(BaseServiceSettings):
    """Settings specific to inventory-service."""

    service_name: str = "inventory-service"
    database_url: str = Field(
        default="",
        validation_alias=AliasChoices("DATABASE_URL", "INVENTORY_DATABASE_URL"),
    )


def get_settings() -> ServiceSettings:
    """Load settings from environment variables."""
    return ServiceSettings()
