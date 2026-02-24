"""
Domain models for review findings.

Design: These are pure data models with no infrastructure dependencies.
They form the core domain — every other layer depends on these, never
the reverse (Dependency Inversion).

Pydantic is used for two reasons:
  1. LLM output validation — if the model returns malformed JSON the
     parse error is caught here before it can cause downstream damage.
  2. Serialization — findings are stored in Postgres as JSONB and
     returned from the API as JSON with zero extra mapping code.
"""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


class Severity(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


class Category(str, Enum):
    BUG = "bug"
    SECURITY = "security"
    PERFORMANCE = "performance"
    STYLE = "style"
    LOGIC = "logic"
    ERROR_HANDLING = "error_handling"
    MAINTAINABILITY = "maintainability"
    TESTING = "testing"


class ReviewFinding(BaseModel):
    """A single actionable finding produced by the Review Agent."""

    file: str = Field(description="File path relative to repo root")
    line_start: int = Field(ge=1, description="Starting line number in the new file")
    line_end: int = Field(ge=1, description="Ending line number in the new file")
    severity: Severity
    category: Category
    confidence: int = Field(ge=1, le=5, description="Model's self-rated confidence 1–5")
    issue: str = Field(description="Clear, specific description of the problem")
    suggestion: str = Field(description="Actionable fix recommendation")
    suggested_code: str | None = Field(
        default=None, description="Corrected code snippet when applicable"
    )
    reasoning: str = Field(
        description="Chain-of-thought: why this is a genuine issue"
    )

    def overlaps_with(self, other: ReviewFinding) -> bool:
        """Return True if two findings cover the same file/line/category."""
        return (
            self.file == other.file
            and self.category == other.category
            and not (self.line_end < other.line_start or self.line_start > other.line_end)
        )


class FindingsList(BaseModel):
    """Wrapper so the Review Agent always returns a JSON object, not an array."""

    findings: list[ReviewFinding]


class ReviewResult(BaseModel):
    """Aggregated output of a full PR review, ready to post to GitHub."""

    findings: list[ReviewFinding]
    summary: str = Field(description="1–2 sentence overall assessment")
    files_reviewed: int
    files_skipped: int
    review_time_ms: int
    estimated_cost_usd: float = Field(default=0.0)
