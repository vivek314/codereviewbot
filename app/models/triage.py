"""
Domain models for the triage step.

The Triage Agent classifies each changed file into one of three
buckets so we can route cheaply: skip auto-generated files, use a
quick scan for low-risk changes, and spend full tokens on critical paths.
"""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


class FileClassification(str, Enum):
    SKIP = "skip"
    QUICK_SCAN = "quick_scan"
    DEEP_REVIEW = "deep_review"


class TriageResult(BaseModel):
    """Classification for a single file."""

    file: str = Field(description="File path relative to repo root")
    classification: FileClassification
    reason: str = Field(description="One-sentence justification for the classification")


class TriageOutput(BaseModel):
    """Complete triage output — one result per changed file."""

    files: list[TriageResult]
