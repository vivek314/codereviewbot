"""
Unit tests for webhook signature verification.

These tests have zero external dependencies — no network, no LLM, no DB.
They verify the security-critical HMAC validation logic.
"""

from __future__ import annotations

import hashlib
import hmac

from app.api.webhooks import verify_github_signature


class TestVerifyGithubSignature:
    def _sign(self, payload: bytes, secret: str) -> str:
        sig = hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()
        return f"sha256={sig}"

    def test_valid_signature_returns_true(self):
        payload = b'{"action": "opened"}'
        secret = "my-secret"
        sig = self._sign(payload, secret)
        assert verify_github_signature(payload, sig, secret) is True

    def test_wrong_secret_returns_false(self):
        payload = b'{"action": "opened"}'
        sig = self._sign(payload, "correct-secret")
        assert verify_github_signature(payload, sig, "wrong-secret") is False

    def test_tampered_payload_returns_false(self):
        payload = b'{"action": "opened"}'
        sig = self._sign(payload, "secret")
        tampered = b'{"action": "closed"}'
        assert verify_github_signature(tampered, sig, "secret") is False

    def test_missing_sha256_prefix_returns_false(self):
        payload = b'{"action": "opened"}'
        raw_hex = hmac.new(b"secret", payload, hashlib.sha256).hexdigest()
        assert verify_github_signature(payload, raw_hex, "secret") is False

    def test_empty_signature_returns_false(self):
        assert verify_github_signature(b"payload", "", "secret") is False
