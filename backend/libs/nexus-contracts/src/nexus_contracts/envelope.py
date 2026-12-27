"""Versioned integration event envelope."""

from datetime import UTC, datetime
from typing import Generic, TypeVar
import uuid

from pydantic import BaseModel, Field

PayloadT = TypeVar("PayloadT", bound=BaseModel)


class EventEnvelope(BaseModel, Generic[PayloadT]):
    """Standard metadata wrapper for asynchronous domain integration events."""

    event_id: uuid.UUID = Field(default_factory=uuid.uuid4)
    event_type: str
    schema_version: str = "1.0"
    occurred_at: datetime = Field(default_factory=lambda: datetime.now(tz=UTC))
    tenant_id: uuid.UUID
    correlation_id: str
    producer: str
    payload: PayloadT
