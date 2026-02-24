"""
GitHub API client.

Design:
  - GitHubClientProtocol defines the interface (Dependency Inversion).
    The pipeline depends on the protocol, never on the concrete class.
    This makes the pipeline trivially testable — swap in a fake client.

  - GitHubClient is the single concrete implementation for Phase 1.
    All HTTP calls go through httpx.AsyncClient for async compatibility.

  - Authentication is delegated to GitHubAuthProvider (Single
    Responsibility). The client only knows how to make API calls.

  - Retry logic uses tenacity to handle transient GitHub 5xx / rate
    limit responses without littering the call-sites with try/except.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

import httpx
from tenacity import retry, retry_if_exception, stop_after_attempt, wait_exponential

from app.github.auth import GitHubAuthProvider
from app.observability.logging import get_logger

logger = get_logger(__name__)

_GITHUB_API = "https://api.github.com"
_ACCEPT_JSON = "application/vnd.github+json"
_ACCEPT_DIFF = "application/vnd.github.v3.diff"
_ACCEPT_RAW = "application/vnd.github.v3.raw"


# ── Protocol (Interface) ──────────────────────────────────────────────────────

@runtime_checkable
class GitHubClientProtocol(Protocol):
    """
    Interface for all GitHub API operations the pipeline needs.

    Keeping this minimal (Interface Segregation) means test doubles only
    have to implement what they actually use.
    """

    async def get_pr_diff(self, repo: str, pr_number: int) -> str: ...

    async def get_pr_files(self, repo: str, pr_number: int) -> list[dict]:  # type: ignore[type-arg]
        ...

    async def get_file_content(self, repo: str, path: str, ref: str) -> str: ...

    async def post_review(
        self,
        repo: str,
        pr_number: int,
        comments: list[dict],  # type: ignore[type-arg]
        body: str,
    ) -> dict:  # type: ignore[type-arg]
        ...


# ── Helpers ───────────────────────────────────────────────────────────────────

def _is_transient(exc: BaseException) -> bool:
    """Retry on server errors and rate limits; not on 4xx client errors."""
    if isinstance(exc, httpx.HTTPStatusError):
        return exc.response.status_code in (429, 500, 502, 503, 504)
    return isinstance(exc, (httpx.TimeoutException, httpx.NetworkError))


# ── Concrete Implementation ───────────────────────────────────────────────────

class GitHubClient:
    """
    Production GitHub API client using GitHub App authentication.

    Usage:
        client = GitHubClient()
        diff = await client.get_pr_diff("owner/repo", 42)
    """

    def __init__(self) -> None:
        self._auth = GitHubAuthProvider()

    async def _get_installation_token(self, repo_full_name: str) -> str:
        """Return a valid installation access token, refreshing if needed."""
        cached = self._auth.get_cached_token(repo_full_name)
        if cached:
            return cached

        jwt_token = self._auth.generate_jwt()
        headers = {
            "Authorization": f"Bearer {jwt_token}",
            "Accept": _ACCEPT_JSON,
        }

        async with httpx.AsyncClient(timeout=15.0) as http:
            # Step 1: resolve installation ID for this repo
            resp = await http.get(
                f"{_GITHUB_API}/repos/{repo_full_name}/installation",
                headers=headers,
            )
            resp.raise_for_status()
            installation_id: int = resp.json()["id"]

            # Step 2: exchange for an installation access token
            resp = await http.post(
                f"{_GITHUB_API}/app/installations/{installation_id}/access_tokens",
                headers=headers,
            )
            resp.raise_for_status()
            data = resp.json()

        token: str = data["token"]
        # GitHub returns expires_at as ISO 8601; convert to unix for cache
        import datetime

        expires_at_str: str = data.get("expires_at", "")
        try:
            expires_at = datetime.datetime.fromisoformat(
                expires_at_str.replace("Z", "+00:00")
            ).timestamp()
        except ValueError:
            import time
            expires_at = time.time() + 3600

        self._auth.cache_token(repo_full_name, token, expires_at)
        logger.debug("Refreshed GitHub installation token", repo=repo_full_name)
        return token

    def _auth_headers(self, token: str) -> dict[str, str]:
        return {"Authorization": f"token {token}", "Accept": _ACCEPT_JSON}

    # ── Public API ────────────────────────────────────────────────────────

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=20),
        retry=retry_if_exception(_is_transient),
        reraise=True,
    )
    async def get_pr_diff(self, repo: str, pr_number: int) -> str:
        """Return the unified diff for a pull request."""
        token = await self._get_installation_token(repo)
        async with httpx.AsyncClient(timeout=30.0) as http:
            resp = await http.get(
                f"{_GITHUB_API}/repos/{repo}/pulls/{pr_number}",
                headers={"Authorization": f"token {token}", "Accept": _ACCEPT_DIFF},
            )
            resp.raise_for_status()
            return resp.text

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=20),
        retry=retry_if_exception(_is_transient),
        reraise=True,
    )
    async def get_pr_files(self, repo: str, pr_number: int) -> list[dict]:  # type: ignore[type-arg]
        """Return the list of files changed in a PR with patch info."""
        token = await self._get_installation_token(repo)
        async with httpx.AsyncClient(timeout=30.0) as http:
            resp = await http.get(
                f"{_GITHUB_API}/repos/{repo}/pulls/{pr_number}/files",
                params={"per_page": 100},
                headers=self._auth_headers(token),
            )
            resp.raise_for_status()
            return resp.json()  # type: ignore[no-any-return]

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=20),
        retry=retry_if_exception(_is_transient),
        reraise=True,
    )
    async def get_file_content(self, repo: str, path: str, ref: str) -> str:
        """Return raw file content at a specific commit SHA."""
        token = await self._get_installation_token(repo)
        async with httpx.AsyncClient(timeout=30.0) as http:
            resp = await http.get(
                f"{_GITHUB_API}/repos/{repo}/contents/{path}",
                params={"ref": ref},
                headers={"Authorization": f"token {token}", "Accept": _ACCEPT_RAW},
            )
            if resp.status_code == 404:
                logger.warning("File not found", repo=repo, path=path, ref=ref)
                return ""
            resp.raise_for_status()
            return resp.text

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=20),
        retry=retry_if_exception(_is_transient),
        reraise=True,
    )
    async def post_review(
        self,
        repo: str,
        pr_number: int,
        comments: list[dict],  # type: ignore[type-arg]
        body: str,
    ) -> dict:  # type: ignore[type-arg]
        """
        Post an inline review to a pull request.

        `comments` follows GitHub's review comment schema:
            [{"path": "file.py", "line": 42, "body": "..."}]
        """
        token = await self._get_installation_token(repo)
        payload = {
            "body": body,
            "event": "COMMENT",
            "comments": comments,
        }
        async with httpx.AsyncClient(timeout=30.0) as http:
            resp = await http.post(
                f"{_GITHUB_API}/repos/{repo}/pulls/{pr_number}/reviews",
                headers=self._auth_headers(token),
                json=payload,
            )
            resp.raise_for_status()
            logger.info(
                "Posted GitHub review",
                repo=repo,
                pr_number=pr_number,
                comment_count=len(comments),
            )
            return resp.json()  # type: ignore[no-any-return]
