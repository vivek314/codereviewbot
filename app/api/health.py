"""
Health check endpoints.

Two tiers:
  /health         — shallow, fast (used by load balancers, uptime monitors)
  /health/detailed — deep check of every dependency (used by on-call alerts)

Design: health checks are read-only and have no side effects. They're
separated from the business logic router so they can be excluded from
authentication middleware if needed.
"""

from __future__ import annotations

import time

import httpx
from fastapi import APIRouter
from fastapi import status as http_status
from fastapi.responses import JSONResponse

from app.config import settings
from app.observability.logging import get_logger

logger = get_logger(__name__)
router = APIRouter(tags=["health"])

_START_TIME = time.time()


@router.get("/health")
async def health_check() -> dict:  # type: ignore[type-arg]
    """Shallow health check — always fast."""
    return {
        "status": "healthy",
        "version": settings.app_version,
        "environment": settings.environment,
        "uptime_seconds": int(time.time() - _START_TIME),
    }


@router.get("/health/detailed")
async def health_check_detailed() -> JSONResponse:
    """Deep health check — verifies all external dependencies."""
    checks: dict[str, str] = {}
    overall_healthy = True

    # Redis
    try:
        import redis.asyncio as aioredis

        r = aioredis.from_url(settings.redis_url, socket_connect_timeout=2)
        await r.ping()
        await r.aclose()
        checks["redis"] = "connected"
    except Exception as exc:
        checks["redis"] = f"error: {exc}"
        overall_healthy = False

    # Qdrant
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            resp = await client.get(f"{settings.qdrant_url}/healthz")
            checks["qdrant"] = "connected" if resp.status_code == 200 else f"http_{resp.status_code}"
            if resp.status_code != 200:
                overall_healthy = False
    except Exception as exc:
        checks["qdrant"] = f"error: {exc}"
        overall_healthy = False

    # Anthropic API reachability (just a DNS/connectivity check)
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            resp = await client.get("https://api.anthropic.com", follow_redirects=True)
            checks["anthropic_api"] = "reachable"
    except Exception as exc:
        checks["anthropic_api"] = f"error: {exc}"
        # Not marked unhealthy — outage would show up in reviews, not startup

    status_code = http_status.HTTP_200_OK if overall_healthy else http_status.HTTP_503_SERVICE_UNAVAILABLE
    return JSONResponse(
        status_code=status_code,
        content={
            "status": "healthy" if overall_healthy else "degraded",
            "dependencies": checks,
            "version": settings.app_version,
        },
    )
