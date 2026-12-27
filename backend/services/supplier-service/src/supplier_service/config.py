"""Service configuration for supplier-service."""

from pydantic import AliasChoices, Field

from nexus_common.config import BaseServiceSettings


class ServiceSettings(BaseServiceSettings):
    """Settings specific to supplier-service."""

    service_name: str = "supplier-service"
    database_url: str = Field(
        default="",
        validation_alias=AliasChoices("DATABASE_URL", "SUPPLIER_DATABASE_URL"),
    )


def get_settings() -> ServiceSettings:
    """Load settings from environment variables."""
    return ServiceSettings()
