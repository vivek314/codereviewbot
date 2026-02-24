"""
GitHub webhook payload parsing.

Design: parse_pr_webhook is a pure function — no I/O, no side effects.
It maps the raw GitHub JSON blob to a typed dict that the API handler
can safely pass to the queue. Keeping parsing separate from handling
(Single Responsibility) makes unit testing trivial.
"""

from __future__ import annotations

from typing import TypedDict


class PRWebhookPayload(TypedDict):
    repo: str
    pr_number: int
    action: str
    head_sha: str
    base_sha: str
    pr_title: str
    pr_body: str
    author: str
    installation_id: int


_REVIEWABLE_ACTIONS = frozenset({"opened", "synchronize", "reopened"})


def parse_pr_webhook(data: dict) -> PRWebhookPayload | None:  # type: ignore[type-arg]
    """
    Parse a raw GitHub pull_request webhook payload.

    Returns None for events we don't need to review (closed, labeled, etc.).
    Returns a typed PRWebhookPayload for actionable events.
    """
    action: str = data.get("action", "")
    if action not in _REVIEWABLE_ACTIONS:
        return None

    pr = data.get("pull_request", {})
    repo = data.get("repository", {}).get("full_name", "")
    installation_id = data.get("installation", {}).get("id", 0)

    return PRWebhookPayload(
        repo=repo,
        pr_number=pr.get("number", 0),
        action=action,
        head_sha=pr.get("head", {}).get("sha", ""),
        base_sha=pr.get("base", {}).get("sha", ""),
        pr_title=pr.get("title", ""),
        pr_body=pr.get("body") or "",
        author=pr.get("user", {}).get("login", ""),
        installation_id=installation_id,
    )
