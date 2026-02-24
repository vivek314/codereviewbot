"""
arq background worker entry point.

Phase 1: Stub — defines the task function signature and worker settings
so the file exists and imports cleanly. The actual task body will be
wired to the full pipeline in Phase 5.

To run (Phase 5+):
    python -m app.worker
"""

from __future__ import annotations

from arq.connections import RedisSettings

from app.config import settings
from app.observability.logging import get_logger, setup_logging

setup_logging(settings.log_level)
logger = get_logger(__name__)


async def review_task(ctx: dict, repo: str, pr_number: int, **kwargs: str) -> None:  # type: ignore[type-arg]
    """
    Background task: run a full PR review.

    ctx is injected by arq and contains the Redis connection.
    All keyword arguments mirror run_review()'s signature.
    """
    from app.core.pipeline import run_review

    await run_review(repo=repo, pr_number=pr_number, **kwargs)  # type: ignore[arg-type]


class WorkerSettings:
    """arq worker configuration."""

    functions = [review_task]
    redis_settings = RedisSettings.from_dsn(settings.redis_url)
    max_jobs = 10
    job_timeout = settings.review_timeout_seconds
    retry_jobs = True
    max_tries = 3
    health_check_interval = 30


if __name__ == "__main__":
    import asyncio

    from arq import run_worker

    asyncio.run(run_worker(WorkerSettings))  # type: ignore[arg-type]
