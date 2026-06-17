"""Schemas for the aggregate dashboard endpoint."""

from __future__ import annotations

from pydantic import BaseModel


class DashboardMetrics(BaseModel):
    total_reviews: int
    reviews_by_status: dict[str, int]

    total_findings: int
    findings_by_severity: dict[str, int]
    findings_by_category: dict[str, int]

    accepted_count: int
    dismissed_count: int
    open_count: int
    reviewed_count: int

    # estimated precision = accepted / reviewed (accepted + dismissed)
    estimated_precision: float | None = None


