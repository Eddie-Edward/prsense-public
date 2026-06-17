"""Schemas for findings and feedback actions."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class FindingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    review_id: int
    rule_id: str
    provider: str
    file_path: str | None = None
    line_number: int | None = None
    severity: str
    category: str
    title: str
    explanation: str
    suggested_fix: str
    code_snippet: str | None = None
    confidence: float
    status: str
    reviewed_at: datetime | None = None


class FindingFeedback(BaseModel):
    # "accepted", "dismissed", or "open" to reset.
    status: str = Field(..., pattern="^(accepted|dismissed|open)$")


