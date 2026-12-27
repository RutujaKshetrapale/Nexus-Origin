"""Unit tests for nexus_contracts."""

import uuid

from pydantic import BaseModel

from nexus_contracts import CurrencyCode, EventEnvelope, EventTopic


class _SamplePayload(BaseModel):
    supplier_id: uuid.UUID
    currency: CurrencyCode


def test_event_envelope_serialization() -> None:
    tenant_id = uuid.uuid4()
    supplier_id = uuid.uuid4()
    envelope = EventEnvelope(
        event_type=EventTopic.SUPPLIER_ONBOARDED,
        tenant_id=tenant_id,
        correlation_id="corr-001",
        producer="supplier-service",
        payload=_SamplePayload(supplier_id=supplier_id, currency=CurrencyCode.USD),
    )

    data = envelope.model_dump(mode="json")
    assert data["event_type"] == "supplier.onboarded"
    assert data["schema_version"] == "1.0"
    assert data["payload"]["currency"] == "USD"
