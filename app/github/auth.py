"""
GitHub App authentication helpers.

GitHub Apps authenticate in two steps:
  1. Sign a short-lived JWT with the app's RSA private key.
  2. Exchange the JWT for a per-installation access token (1 hr TTL).

Design:
  - GitHubAuthProvider is a single-responsibility class: it knows
    only about tokens, nothing about PR data.
  - Installation tokens are cached by repo to avoid a round-trip on
    every API call. Cache entries expire 60 s before GitHub revokes them.
  - The private key is read once at construction time and held in memory
    — avoids repeated filesystem I/O.
"""

from __future__ import annotations

import time

import jwt

from app.config import settings
from app.observability.logging import get_logger

logger = get_logger(__name__)

# GitHub requires the JWT to expire within 10 minutes.
_JWT_EXPIRY_SECONDS = 9 * 60
# Installation tokens are valid for 1 hour; we refresh 60 s early.
_TOKEN_REFRESH_BUFFER_SECONDS = 60


class GitHubAuthProvider:
    """Manages JWT generation and installation token caching."""

    def __init__(self) -> None:
        self._private_key: str = self._load_private_key()
        # repo_full_name → (token, expires_at_unix)
        self._token_cache: dict[str, tuple[str, float]] = {}

    def _load_private_key(self) -> str:
        try:
            with open(settings.github_private_key_path) as fh:
                return fh.read()
        except FileNotFoundError as exc:
            raise RuntimeError(
                f"GitHub private key not found at '{settings.github_private_key_path}'. "
                "Download it from your GitHub App settings."
            ) from exc

    def generate_jwt(self) -> str:
        """Return a signed JWT valid for up to 9 minutes."""
        now = int(time.time())
        payload = {
            "iat": now - 60,  # issued-at with 60 s skew tolerance
            "exp": now + _JWT_EXPIRY_SECONDS,
            "iss": str(settings.github_app_id),
        }
        return jwt.encode(payload, self._private_key, algorithm="RS256")

    def get_cached_token(self, repo_full_name: str) -> str | None:
        """Return a cached installation token if it's still valid."""
        entry = self._token_cache.get(repo_full_name)
        if entry is None:
            return None
        token, expires_at = entry
        if time.time() < expires_at - _TOKEN_REFRESH_BUFFER_SECONDS:
            return token
        return None

    def cache_token(self, repo_full_name: str, token: str, expires_at: float) -> None:
        self._token_cache[repo_full_name] = (token, expires_at)

    def invalidate(self, repo_full_name: str) -> None:
        self._token_cache.pop(repo_full_name, None)
