"""Stable shared primitive enums across NEXUS ORIGIN integration contracts."""

from enum import StrEnum


class CurrencyCode(StrEnum):
    """ISO 4217 currency codes used in integration events."""

    USD = "USD"
    EUR = "EUR"
    GBP = "GBP"
    JPY = "JPY"
    INR = "INR"
    SGD = "SGD"


class EventTopic(StrEnum):
    """Canonical integration event topic names."""

    IDENTITY_USER_PROVISIONED = "identity.user.provisioned"
    SUPPLIER_ONBOARDED = "supplier.onboarded"
    SUPPLIER_STATUS_CHANGED = "supplier.status.changed"
    PROCUREMENT_PO_APPROVED = "procurement.po.approved"
    DOCUMENT_VERIFIED = "document.verified"
    SHIPMENT_DELAYED = "shipment.delayed"
    SHIPMENT_DELIVERED = "shipment.delivered"
    INVENTORY_REORDER_TRIGGERED = "inventory.reorder.triggered"
    RISK_ALERT_RAISED = "risk.alert.raised"
    AI_RECOMMENDATION_CREATED = "ai.recommendation.created"
