"""
Application configuration loaded from environment variables.

Design: Pydantic Settings acts as the single source of truth for all
configuration. Validation happens at startup — fail fast if something
is misconfigured rather than discovering it mid-request.

Pattern: Singleton via module-level `settings` instance. All modules
import `from app.config import settings` — never read os.environ directly.
"""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Immutable settings loaded once at startup."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── API Keys (Required) ────────────────────────────────────────────────
    anthropic_api_key: str = Field(..., description="Anthropic API key")
    github_app_id: int = Field(..., description="GitHub App numeric ID")
    github_private_key_path: str = Field(
        ..., description="Path to GitHub App private key (.pem)"
    )
    github_webhook_secret: str = Field(..., description="GitHub webhook HMAC secret")

    # ── Embeddings — at least one required in Phase 3 ─────────────────────
    voyage_api_key: str = Field(default="", description="Voyage AI API key")
    openai_api_key: str = Field(default="", description="OpenAI API key (fallback embeddings)")

    # ── Infrastructure ─────────────────────────────────────────────────────
    database_url: str = Field(
        default="postgresql+asyncpg://codereviewbot:password@localhost:5432/codereviewbot"
    )
    redis_url: str = Field(default="redis://localhost:6379")
    qdrant_url: str = Field(default="http://localhost:6333")

    # ── Observability ──────────────────────────────────────────────────────
    langfuse_public_key: str = Field(default="")
    langfuse_secret_key: str = Field(default="")
    langfuse_host: str = Field(default="https://cloud.langfuse.com")

    # ── LLM Configuration ─────────────────────────────────────────────────
    llm_model: str = Field(default="claude-sonnet-4-6")
    llm_triage_model: str = Field(default="claude-haiku-4-5-20251001")

    # ── Review Behaviour ──────────────────────────────────────────────────
    max_comments_per_review: int = Field(default=15, ge=1, le=50)
    confidence_threshold: int = Field(default=3, ge=1, le=5)
    review_timeout_seconds: int = Field(default=120, ge=30)
    max_files_per_review: int = Field(default=30, ge=1)

    # ── App Meta ──────────────────────────────────────────────────────────
    log_level: str = Field(default="INFO")
    environment: str = Field(default="development")
    app_version: str = Field(default="1.0.0")

    @field_validator("log_level")
    @classmethod
    def validate_log_level(cls, v: str) -> str:
        allowed = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
        upper = v.upper()
        if upper not in allowed:
            raise ValueError(f"log_level must be one of {allowed}")
        return upper

    @field_validator("environment")
    @classmethod
    def validate_environment(cls, v: str) -> str:
        allowed = {"development", "staging", "production"}
        lower = v.lower()
        if lower not in allowed:
            raise ValueError(f"environment must be one of {allowed}")
        return lower

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @property
    def observability_enabled(self) -> bool:
        return bool(self.langfuse_public_key and self.langfuse_secret_key)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the cached Settings singleton."""
    return Settings()


# Module-level singleton — import this everywhere.
settings: Settings = get_settings()
