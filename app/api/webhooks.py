"""
GitHub webhook endpoint.

Responsibilities (Single Responsibility per function):
  - verify_signature:  authenticate the request via HMAC-SHA256.
  - github_webhook:    parse the event and enqueue a review job.

Design decisions:
  - Signature verification happens before any JSON parsing to avoid
    processing unauthenticated payloads.
  - The handler is intentionally thin — it validates, extracts, enqueues,
    and returns immediately (< 1 ms). The actual review happens in the
    background worker. GitHub requires a webhook response within 10 s.
  - In Phase 1 (no queue yet) we call run_review directly, but wrapped
    in asyncio to keep the interface identical to Phase 5.
"""

from __future__ import annotations

import hashlib
import hmac
import uuid

import structlog
from fastapi import APIRouter, Header, HTTPException, Request
from fastapi import status as http_status

from app.config import settings
from app.github.webhooks import parse_pr_webhook
from app.observability.logging import get_logger

logger = get_logger(__name__)
router = APIRouter(tags=["webhooks"])


# ── Security ──────────────────────────────────────────────────────────────────

def verify_github_signature(payload: bytes, signature_header: str, secret: str) -> bool:
    """
    Validate GitHub's HMAC-SHA256 webhook signature.

    Uses hmac.compare_digest to prevent timing attacks.
    """
    if not signature_header.startswith("sha256="):
        return False
    expected = "sha256=" + hmac.new(
        secret.encode("utf-8"), payload, hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(expected, signature_header)


# ── Endpoint ──────────────────────────────────────────────────────────────────

@router.post("/webhooks/github", status_code=http_status.HTTP_202_ACCEPTED)
async def github_webhook(
    request: Request,
    x_hub_signature_256: str = Header(..., alias="X-Hub-Signature-256"),
    x_github_event: str = Header(..., alias="X-GitHub-Event"),
    x_github_delivery: str = Header(default="", alias="X-GitHub-Delivery"),
) -> dict:  # type: ignore[type-arg]
    """
    Receive and validate GitHub webhook events.

    Returns 202 Accepted immediately; review processing is async.
    """
    # Bind request-level context to all log lines in this scope
    structlog.contextvars.bind_contextvars(
        request_id=x_github_delivery or str(uuid.uuid4()),
        github_event=x_github_event,
    )

    payload = await request.body()

    # 1. Authenticate
    if not verify_github_signature(payload, x_hub_signature_256, settings.github_webhook_secret):
        logger.warning("Invalid webhook signature received")
        raise HTTPException(
            status_code=http_status.HTTP_401_UNAUTHORIZED,
            detail="Invalid webhook signature",
        )

    # 2. Filter to pull_request events only
    if x_github_event != "pull_request":
        logger.debug("Ignoring non-PR event", event=x_github_event)
        return {"status": "ignored", "event": x_github_event}

    # 3. Parse payload
    data: dict = await request.json()  # type: ignore[assignment]
    pr_payload = parse_pr_webhook(data)

    if pr_payload is None:
        action = data.get("action", "unknown")
        logger.debug("Ignoring PR action", action=action)
        return {"status": "ignored", "action": action}

    logger.info(
        "PR event received",
        repo=pr_payload["repo"],
        pr_number=pr_payload["pr_number"],
        action=pr_payload["action"],
    )

    # 4. Enqueue review job
    #    Phase 1: direct call (synchronous for simplicity)
    #    Phase 5: this becomes `await queue.enqueue(review_task, ...)`
    from app.core.pipeline import run_review  # local import avoids circular deps

    await run_review(
        repo=pr_payload["repo"],
        pr_number=pr_payload["pr_number"],
        head_sha=pr_payload["head_sha"],
        base_sha=pr_payload["base_sha"],
        pr_title=pr_payload["pr_title"],
        pr_body=pr_payload["pr_body"],
        author=pr_payload["author"],
    )

    return {
        "status": "accepted",
        "repo": pr_payload["repo"],
        "pr": pr_payload["pr_number"],
    }
