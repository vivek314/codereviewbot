"""
Shared pytest fixtures for the entire test suite.
"""

from __future__ import annotations

import hashlib
import hmac
import os

# Load test environment BEFORE any app imports so Pydantic Settings
# picks up the test values instead of requiring a real .env file.
os.environ.setdefault("ENV_FILE", ".env.test")
# Directly set the required fields so tests work without any .env file at all
os.environ.setdefault("ANTHROPIC_API_KEY", "sk-ant-test")
os.environ.setdefault("GITHUB_APP_ID", "12345")
os.environ.setdefault("GITHUB_PRIVATE_KEY_PATH", "./tests/fixtures/fake-github.pem")
os.environ.setdefault("GITHUB_WEBHOOK_SECRET", "test-webhook-secret")

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture(scope="session")
def app():
    """Return a fresh FastAPI app instance for the test session."""
    return create_app()


@pytest.fixture(scope="session")
def client(app):
    """Synchronous test client (FastAPI's TestClient wraps httpx)."""
    with TestClient(app) as c:
        yield c


@pytest.fixture
def webhook_secret() -> str:
    return "test-webhook-secret"


@pytest.fixture
def sign_payload(webhook_secret: str):
    """Factory fixture: returns a function that signs a payload bytes."""

    def _sign(payload: bytes) -> str:
        sig = hmac.new(webhook_secret.encode(), payload, hashlib.sha256).hexdigest()
        return f"sha256={sig}"

    return _sign


@pytest.fixture
def sample_pr_payload() -> dict:
    return {
        "action": "opened",
        "number": 42,
        "pull_request": {
            "number": 42,
            "title": "Add awesome feature",
            "body": "This PR adds something great.",
            "user": {"login": "dev-user"},
            "head": {"sha": "abc123def456"},
            "base": {"sha": "000111222333"},
        },
        "repository": {"full_name": "owner/repo"},
        "installation": {"id": 99999},
    }
