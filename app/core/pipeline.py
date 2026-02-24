"""
Main review pipeline orchestrator.

Phase 1 — Skeleton:
  Fetch PR files → post acknowledgment comment.
  No LLM calls yet. Just proves the end-to-end plumbing works.

Phase 2+ will replace the body of run_review with:
  ContextBuilder → TriageAgent → ReviewAgent (parallel) → Synthesizer → Commenter

Design: run_review is the single entry point for both the webhook handler
(Phase 1 direct call) and the arq worker (Phase 5 queue). Keeping the
signature stable means Phase 5 requires zero changes to calling code.
"""

from __future__ import annotations

import time

from app.api.dependencies import get_github_client
from app.observability.logging import get_logger

logger = get_logger(__name__)


async def run_review(
    repo: str,
    pr_number: int,
    head_sha: str,
    base_sha: str,
    pr_title: str,
    pr_body: str,
    author: str,
) -> None:
    """
    Orchestrate a full PR review.

    This is the stable public interface. Internal implementation
    will grow phase by phase without changing the signature.
    """
    start = time.monotonic()
    logger.info(
        "Review started",
        repo=repo,
        pr_number=pr_number,
        head_sha=head_sha[:8],
        author=author,
    )

    github = get_github_client()

    try:
        # ── Phase 1: Fetch files and post acknowledgment ──────────────────
        files = await github.get_pr_files(repo, pr_number)
        file_count = len(files)

        filenames = [f["filename"] for f in files[:10]]
        truncated = file_count > 10

        file_list = "\n".join(f"- `{name}`" for name in filenames)
        if truncated:
            file_list += f"\n- _…and {file_count - 10} more_"

        body = (
            "## 🤖 CodeReviewBot\n\n"
            f"**PR:** {pr_title}\n"
            f"**Author:** @{author}\n"
            f"**Files changed:** {file_count}\n\n"
            f"### Changed files\n{file_list}\n\n"
            "_Full AI-powered review coming in Phase 2. "
            "Infrastructure ✅ — LLM pipeline 🔜_"
        )

        await github.post_review(
            repo=repo,
            pr_number=pr_number,
            comments=[],
            body=body,
        )

        elapsed_ms = int((time.monotonic() - start) * 1000)
        logger.info(
            "Review completed",
            repo=repo,
            pr_number=pr_number,
            files_total=file_count,
            latency_ms=elapsed_ms,
        )

    except Exception:
        elapsed_ms = int((time.monotonic() - start) * 1000)
        logger.exception(
            "Review failed",
            repo=repo,
            pr_number=pr_number,
            latency_ms=elapsed_ms,
        )
        raise
