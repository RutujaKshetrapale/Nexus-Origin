"""Structured logging and validated X-Correlation-ID propagation."""

from contextvars import ContextVar
import json
import logging
import re
from typing import Any
import uuid

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

CORRELATION_ID_HEADER = "X-Correlation-ID"
_CORRELATION_ID_RE = re.compile(r"^[A-Za-z0-9._-]{1,64}$")
_correlation_id_ctx: ContextVar[str] = ContextVar("correlation_id", default="-")


def get_correlation_id() -> str:
    """Return the active request correlation ID."""
    return _correlation_id_ctx.get()


def normalize_correlation_id(raw_value: str | None) -> str:
    """Validate an incoming correlation ID or generate a fresh UUID."""
    if raw_value is not None:
        candidate = raw_value.strip()
        if _CORRELATION_ID_RE.fullmatch(candidate):
            return candidate
    return str(uuid.uuid4())


class _JsonLogFormatter(logging.Formatter):
    """Minimal JSON log formatter attaching service name and correlation ID."""

    def __init__(self, service_name: str) -> None:
        super().__init__()
        self._service_name = service_name

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": self.formatTime(record, self.datefmt),
            "level": record.levelname,
            "service": self._service_name,
            "logger": record.name,
            "correlation_id": get_correlation_id(),
            "message": record.getMessage(),
        }
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


def configure_logging(service_name: str, level: str = "INFO") -> None:
    """Configure root logging with JSON formatting."""
    handler = logging.StreamHandler()
    handler.setFormatter(_JsonLogFormatter(service_name=service_name))

    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(level.upper())


class CorrelationIdMiddleware(BaseHTTPMiddleware):
    """Validate or generate X-Correlation-ID and return it on every response."""

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        correlation_id = normalize_correlation_id(
            request.headers.get(CORRELATION_ID_HEADER)
        )
        token = _correlation_id_ctx.set(correlation_id)
        try:
            response = await call_next(request)
        finally:
            _correlation_id_ctx.reset(token)
        response.headers[CORRELATION_ID_HEADER] = correlation_id
        return response
