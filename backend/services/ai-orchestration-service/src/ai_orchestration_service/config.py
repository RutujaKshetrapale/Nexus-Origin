"""Service configuration for ai-orchestration-service."""

from pydantic import AliasChoices, Field

from nexus_common.config import BaseServiceSettings


class ServiceSettings(BaseServiceSettings):
    """Settings specific to ai-orchestration-service."""

    service_name: str = "ai-orchestration-service"
    database_url: str = Field(
        default="",
        validation_alias=AliasChoices("DATABASE_URL", "AI_DATABASE_URL"),
    )


def get_settings() -> ServiceSettings:
    """Load settings from environment variables."""
    return ServiceSettings()
