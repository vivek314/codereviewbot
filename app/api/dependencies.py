"""
FastAPI dependency injection providers.

Design: Dependencies are thin factory functions, not classes.
FastAPI caches `Depends()` per-request by default, so each request
gets the same GitHubClient instance within that request's lifespan.

Using DI here means:
  - Tests can override `get_github_client` to return a fake.
  - Real code never constructs infrastructure objects directly.
  - Open/Closed: adding a new provider = adding a new function here,
    no changes to existing handlers.
"""

from __future__ import annotations

from functools import lru_cache

from app.github.client import GitHubClient, GitHubClientProtocol


@lru_cache(maxsize=1)
def get_github_client() -> GitHubClientProtocol:
    """
    Return the singleton GitHubClient.

    lru_cache ensures the same client (with its token cache) is reused
    across all requests in the same process.
    """
    return GitHubClient()
