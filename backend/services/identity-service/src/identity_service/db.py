"""Service-owned SQLAlchemy 2.x Base and database manager for identity-service."""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Declarative base owned exclusively by identity-service."""
