"""Request/response schemas for reviews, files, hunks, and snippets."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.finding import FindingOut


class ReviewCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    repo_url: str | None = Field(default=None, max_length=500)
    base_branch: str | None = Field(default=None, max_length=200)
    head_branch: str | None = Field(default=None, max_length=200)
    # Either a pasted unified diff, or use_sample to load the bundled fixture.
    diff_text: str | None = None
    use_sample: bool = False

    @model_validator(mode="after")
    def _require_a_diff(self) -> ReviewCreate:
        if not self.use_sample and not (self.diff_text and self.diff_text.strip()):
            raise ValueError("Provide diff_text or set use_sample=true.")
        return self


class HunkLine(BaseModel):
    type: str  # context | added | removed
    old_lineno: int | None = None
    new_lineno: int | None = None
    content: str


class HunkOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    old_start: int
    old_lines: int
    new_start: int
    new_lines: int
    section_heading: str | None = None
    lines: list[HunkLine]


class ChangedFileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    path: str
    old_path: str | None = None
    change_type: str
    language: str | None = None
    additions: int
    deletions: int
    is_binary: bool
    hunks: list[HunkOut] = []


class ContextSnippetOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    file_path: str
    start_line: int
    end_line: int
    symbol: str | None = None
    reason: str
    score: float
    content: str


class ReviewSummary(BaseModel):
    """Lightweight row for the review list page."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    repo_url: str | None = None
    base_branch: str | None = None
    head_branch: str | None = None
    status: str
    provider: str
    source: str
    created_at: datetime
    completed_at: datetime | None = None

    files_count: int = 0
    findings_count: int = 0
    high_severity_count: int = 0
    accepted_count: int = 0
    dismissed_count: int = 0
    reviewed_count: int = 0
    precision: float | None = None


class ReviewDetail(ReviewSummary):
    error: str | None = None
    files: list[ChangedFileOut] = []
    findings: list[FindingOut] = []
    snippets: list[ContextSnippetOut] = []


class ReviewCreateResponse(BaseModel):
    id: int
    status: str


