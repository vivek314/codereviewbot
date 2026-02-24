"""
Unit tests for GitHub webhook payload parsing.
"""

from __future__ import annotations

from app.github.webhooks import parse_pr_webhook


class TestParsePrWebhook:
    def test_opened_action_returns_payload(self, sample_pr_payload):
        result = parse_pr_webhook(sample_pr_payload)
        assert result is not None
        assert result["repo"] == "owner/repo"
        assert result["pr_number"] == 42
        assert result["action"] == "opened"
        assert result["head_sha"] == "abc123def456"
        assert result["author"] == "dev-user"

    def test_synchronize_action_returns_payload(self, sample_pr_payload):
        sample_pr_payload["action"] = "synchronize"
        result = parse_pr_webhook(sample_pr_payload)
        assert result is not None
        assert result["action"] == "synchronize"

    def test_closed_action_returns_none(self, sample_pr_payload):
        sample_pr_payload["action"] = "closed"
        result = parse_pr_webhook(sample_pr_payload)
        assert result is None

    def test_labeled_action_returns_none(self, sample_pr_payload):
        sample_pr_payload["action"] = "labeled"
        result = parse_pr_webhook(sample_pr_payload)
        assert result is None
