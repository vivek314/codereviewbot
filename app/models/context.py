"""
Models representing the assembled context passed into the review pipeline.

Design: ReviewContext is the single payload object the pipeline produces
in the Context Builder step and threads through triage → review → synthesis.
Using a typed model (rather than raw dicts) means every stage gets IDE
autocompletion and mypy guarantees — not just the LLM boundary.
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class ChangedFile(BaseModel):
    """Metadata + content for one file changed in the PR."""

    filename: str
    status: str = Field(description="added | modified | removed | renamed")
    additions: int
    deletions: int
    patch: str = Field(default="", description="Unified diff patch for this file")
    full_content: str = Field(
        default="",
        description="Full file content at head SHA (empty for deleted files)",
    )


class ReviewContext(BaseModel):
    """
    Everything the pipeline needs to produce a review.
    Built once by ContextBuilder and passed through all pipeline stages.
    """

    repo: str = Field(description="owner/repo")
    pr_number: int
    head_sha: str = Field(description="SHA of the PR head commit")
    base_sha: str = Field(description="SHA of the base branch commit")
    pr_title: str
    pr_body: str
    author: str
    files: list[ChangedFile]
    raw_diff: str = Field(default="", description="Full unified diff of the PR")
    repo_context: str = Field(
        default="",
        description="RAG-retrieved conventions from the repository (Phase 3+)",
    )

    @property
    def total_files(self) -> int:
        return len(self.files)
