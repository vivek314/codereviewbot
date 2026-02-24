"""
Structured logging setup using structlog.

Design: Configure once at application startup (called from main.py).
Every log entry is JSON in production, human-readable in development.
All log records carry a correlation `request_id` automatically via
contextvars — set once per request in middleware, available everywhere.

Pattern: Context variable injection (structlog.contextvars) means
business logic never needs to pass a logger or request_id around.
"""

from __future__ import annotations

import logging
import sys

import structlog
from structlog.types import EventDict, Processor


def _add_app_context(
    logger: logging.Logger,  # noqa: ARG001
    method: str,  # noqa: ARG001
    event_dict: EventDict,
) -> EventDict:
    """Inject static app metadata into every log record."""
    from app.config import settings

    event_dict["app"] = "codereviewbot"
    event_dict["env"] = settings.environment
    return event_dict


def _drop_color_message_key(
    logger: logging.Logger,  # noqa: ARG001
    method: str,  # noqa: ARG001
    event_dict: EventDict,
) -> EventDict:
    """Remove uvicorn's color_message key — it's noise in JSON logs."""
    event_dict.pop("color_message", None)
    return event_dict


def setup_logging(log_level: str = "INFO") -> None:
    """
    Configure structlog for the entire application.

    Call exactly once, at the very start of main.py before any imports
    that might emit log lines.
    """
    is_development = log_level == "DEBUG" or _is_dev_environment()

    shared_processors: list[Processor] = [
        structlog.contextvars.merge_contextvars,  # pulls in request_id etc.
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        _add_app_context,
        _drop_color_message_key,
    ]

    if is_development:
        # Human-readable coloured output for local dev
        renderer: Processor = structlog.dev.ConsoleRenderer(colors=True)
    else:
        # Machine-readable JSON for production / log aggregators
        renderer = structlog.processors.JSONRenderer()

    structlog.configure(
        processors=[*shared_processors, renderer],
        wrapper_class=structlog.make_filtering_bound_logger(
            getattr(logging, log_level.upper(), logging.INFO)
        ),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(file=sys.stdout),
        cache_logger_on_first_use=True,
    )

    # Also configure stdlib logging so uvicorn / SQLAlchemy logs flow through
    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=getattr(logging, log_level.upper(), logging.INFO),
    )


def _is_dev_environment() -> bool:
    try:
        from app.config import settings

        return settings.environment == "development"
    except Exception:
        return True


def get_logger(name: str | None = None) -> structlog.BoundLogger:
    """Return a named structlog logger. Thin wrapper for consistent imports."""
    return structlog.get_logger(name)
