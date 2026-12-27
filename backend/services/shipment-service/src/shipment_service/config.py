"""Service configuration for shipment-service."""

from pydantic import AliasChoices, Field

from nexus_common.config import BaseServiceSettings


class ServiceSettings(BaseServiceSettings):
    """Settings specific to shipment-service."""

    service_name: str = "shipment-service"
    database_url: str = Field(
        default="",
        validation_alias=AliasChoices("DATABASE_URL", "SHIPMENT_DATABASE_URL"),
    )


def get_settings() -> ServiceSettings:
    """Load settings from environment variables."""
    return ServiceSettings()
