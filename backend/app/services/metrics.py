"""Aggregation helpers for review summaries and the dashboard.

Centralizes the counting logic (findings by severity, accepted/dismissed,
estimated precision) so the API routes stay thin and the math is unit-testable.
"""

from __future__ import annotations

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import ChangedFile, Finding, Review
from app.models.enums import FindingCategory, FindingStatus, ReviewStatus, Severity
from app.schemas.dashboard import DashboardMetrics
from app.schemas.review import ReviewSummary


def _precision(accepted: int, dismissed: int) -> float | None:
    reviewed = accepted + dismissed
    if reviewed == 0:
        return None
    return round(accepted / reviewed, 4)


def build_review_summary(session: Session, review: Review) -> ReviewSummary:
    files_count = (
        session.query(func.count(ChangedFile.id))
        .filter(ChangedFile.review_id == review.id)
        .scalar()
    ) or 0

    rows = (
        session.query(Finding.severity, Finding.status, func.count(Finding.id))
        .filter(Finding.review_id == review.id)
        .group_by(Finding.severity, Finding.status)
        .all()
    )

    findings_count = 0
    high_severity_count = 0
    accepted_count = 0
    dismissed_count = 0
    for severity, status, count in rows:
        findings_count += count
        if severity == Severity.HIGH.value:
            high_severity_count += count
        if status == FindingStatus.ACCEPTED.value:
            accepted_count += count
        elif status == FindingStatus.DISMISSED.value:
            dismissed_count += count

    reviewed_count = accepted_count + dismissed_count

    return ReviewSummary(
        id=review.id,
        name=review.name,
        repo_url=review.repo_url,
        base_branch=review.base_branch,
        head_branch=review.head_branch,
        status=review.status,
        provider=review.provider,
        source=review.source,
        created_at=review.created_at,
        completed_at=review.completed_at,
        files_count=files_count,
        findings_count=findings_count,
        high_severity_count=high_severity_count,
        accepted_count=accepted_count,
        dismissed_count=dismissed_count,
        reviewed_count=reviewed_count,
        precision=_precision(accepted_count, dismissed_count),
    )


def compute_dashboard_metrics(session: Session) -> DashboardMetrics:
    total_reviews = session.query(func.count(Review.id)).scalar() or 0

    reviews_by_status = {status.value: 0 for status in ReviewStatus}
    for status, count in (
        session.query(Review.status, func.count(Review.id)).group_by(Review.status).all()
    ):
        reviews_by_status[status] = count

    findings_by_severity = {sev.value: 0 for sev in Severity}
    findings_by_category = {cat.value: 0 for cat in FindingCategory}
    status_counts = {st.value: 0 for st in FindingStatus}
    total_findings = 0

    for severity, category, status, count in (
        session.query(
            Finding.severity, Finding.category, Finding.status, func.count(Finding.id)
        )
        .group_by(Finding.severity, Finding.category, Finding.status)
        .all()
    ):
        total_findings += count
        findings_by_severity[severity] = findings_by_severity.get(severity, 0) + count
        findings_by_category[category] = findings_by_category.get(category, 0) + count
        status_counts[status] = status_counts.get(status, 0) + count

    accepted = status_counts.get(FindingStatus.ACCEPTED.value, 0)
    dismissed = status_counts.get(FindingStatus.DISMISSED.value, 0)
    open_count = status_counts.get(FindingStatus.OPEN.value, 0)

    return DashboardMetrics(
        total_reviews=total_reviews,
        reviews_by_status=reviews_by_status,
        total_findings=total_findings,
        findings_by_severity=findings_by_severity,
        findings_by_category=findings_by_category,
        accepted_count=accepted,
        dismissed_count=dismissed,
        open_count=open_count,
        reviewed_count=accepted + dismissed,
        estimated_precision=_precision(accepted, dismissed),
    )


