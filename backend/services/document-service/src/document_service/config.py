"""Service configuration for document-service."""

from pydantic import AliasChoices, Field

from nexus_common.config import BaseServiceSettings


class ServiceSettings(BaseServiceSettings):
    """Settings specific to document-service."""

    service_name: str = "document-service"
    database_url: str = Field(
        default="",
        validation_alias=AliasChoices("DATABASE_URL", "DOCUMENT_DATABASE_URL"),
    )
    storage_connection_string: str = Field(
        default="",
        validation_alias=AliasChoices(
            "AZURE_STORAGE_CONNECTION_STRING",
            "DOCUMENT_STORAGE_CONNECTION_STRING",
        ),
    )


def get_settings() -> ServiceSettings:
    """Load settings from environment variables."""
    return ServiceSettings()
