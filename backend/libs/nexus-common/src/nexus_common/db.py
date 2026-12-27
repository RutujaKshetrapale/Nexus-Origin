"""Minimal async SQLAlchemy 2.x engine and session management."""

from collections.abc import AsyncIterator
import logging

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

logger = logging.getLogger(__name__)


class DatabaseManager:
    """Manages a service-local SQLAlchemy async engine and session factory."""

    def __init__(
        self,
        database_url: str,
        pool_size: int = 5,
        max_overflow: int = 5,
    ) -> None:
        self._database_url = database_url
        self._engine: AsyncEngine | None = None
        self._session_factory: async_sessionmaker[AsyncSession] | None = None
        if database_url:
            self._engine = create_async_engine(
                database_url,
                pool_pre_ping=True,
                pool_size=pool_size,
                max_overflow=max_overflow,
            )
            self._session_factory = async_sessionmaker(
                self._engine,
                expire_on_commit=False,
                class_=AsyncSession,
            )

    @property
    def is_configured(self) -> bool:
        return self._engine is not None

    async def check_health(self) -> bool:
        """Execute a lightweight connectivity probe against the service database."""
        if self._engine is None:
            return False
        try:
            async with self._engine.connect() as conn:
                await conn.execute(text("SELECT 1"))
            return True
        except Exception:
            logger.exception("Database readiness probe failed")
            return False

    async def get_session(self) -> AsyncIterator[AsyncSession]:
        """Yield an async SQLAlchemy session for FastAPI dependency injection."""
        if self._session_factory is None:
            raise RuntimeError("DatabaseManager is not configured with a database_url.")
        async with self._session_factory() as session:
            yield session

    async def dispose(self) -> None:
        """Close pooled database connections on shutdown."""
        if self._engine is not None:
            await self._engine.dispose()
