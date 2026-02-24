"""
FastAPI application factory.

Design: create_app() is an application factory (as opposed to a module-level
`app = FastAPI()`). Benefits:
  - Testing: each test can call create_app() for a fresh isolated instance.
  - Configuration injection: the factory can accept overrides.
  - Clarity: startup/shutdown lifecycle is explicit and in one place.

The module-level `app` at the bottom is the entry point for uvicorn.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncGenerator

import structlog
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.api.health import router as health_router
from app.api.webhooks import router as webhook_router
from app.config import settings
from app.observability.logging import setup_logging


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncGenerator[None, None]:
    """
    Application lifespan: runs setup on startup, teardown on shutdown.
    Using the modern lifespan context manager (replaces @app.on_event).
    """
    # ── Startup ───────────────────────────────────────────────────────────
    setup_logging(settings.log_level)
    log = structlog.get_logger(__name__)
    log.info(
        "CodeReviewBot starting",
        version=settings.app_version,
        environment=settings.environment,
        model=settings.llm_model,
    )

    yield  # Application runs here

    # ── Shutdown ──────────────────────────────────────────────────────────
    log.info("CodeReviewBot shutting down")


def create_app() -> FastAPI:
    """Construct and configure the FastAPI application."""
    application = FastAPI(
        title="CodeReviewBot",
        description="AI-powered GitHub PR review agent",
        version=settings.app_version,
        # Disable docs in production to reduce attack surface
        docs_url=None if settings.is_production else "/docs",
        redoc_url=None if settings.is_production else "/redoc",
        lifespan=lifespan,
    )

    # ── Routers ───────────────────────────────────────────────────────────
    application.include_router(health_router)
    application.include_router(webhook_router)

    # ── Global exception handler ──────────────────────────────────────────
    @application.exception_handler(Exception)
    async def unhandled_exception_handler(
        request: Request, exc: Exception
    ) -> JSONResponse:
        log = structlog.get_logger(__name__)
        log.exception(
            "Unhandled exception",
            path=request.url.path,
            method=request.method,
        )
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal server error"},
        )

    return application


# ── Entry point for uvicorn ───────────────────────────────────────────────────
app: FastAPI = create_app()
