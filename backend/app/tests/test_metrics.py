"""Tests for metric aggregation (summaries, precision, dashboard)."""

from __future__ import annotations

from app.models import Finding, Review
from app.models.enums import FindingStatus, ReviewStatus, Severity
from app.services.metrics import build_review_summary, compute_dashboard_metrics


def _make_review(session, name="r") -> Review:
    review = Review(name=name, diff_text="x", status=ReviewStatus.COMPLETED.value)
    session.add(review)
    session.commit()
    session.refresh(review)
    return review


def _add_finding(session, review, severity, status=FindingStatus.OPEN.value, category="security"):
    finding = Finding(
        review_id=review.id,
        rule_id="r/x",
        severity=severity,
        category=category,
        title="t",
        explanation="e",
        suggested_fix="f",
        status=status,
        confidence=0.8,
    )
    session.add(finding)
    session.commit()
    return finding


def test_summary_counts(session):
    review = _make_review(session)
    _add_finding(session, review, Severity.HIGH.value)
    _add_finding(session, review, Severity.HIGH.value, FindingStatus.ACCEPTED.value)
    _add_finding(session, review, Severity.LOW.value, FindingStatus.DISMISSED.value)

    summary = build_review_summary(session, review)
    assert summary.findings_count == 3
    assert summary.high_severity_count == 2
    assert summary.accepted_count == 1
    assert summary.dismissed_count == 1
    assert summary.reviewed_count == 2


def test_precision_is_accepted_over_reviewed(session):
    review = _make_review(session)
    _add_finding(session, review, Severity.HIGH.value, FindingStatus.ACCEPTED.value)
    _add_finding(session, review, Severity.HIGH.value, FindingStatus.ACCEPTED.value)
    _add_finding(session, review, Severity.MEDIUM.value, FindingStatus.DISMISSED.value)

    summary = build_review_summary(session, review)
    # 2 accepted / 3 reviewed
    assert summary.precision == round(2 / 3, 4)


def test_precision_is_none_without_feedback(session):
    review = _make_review(session)
    _add_finding(session, review, Severity.LOW.value)
    summary = build_review_summary(session, review)
    assert summary.precision is None


def test_dashboard_aggregates_across_reviews(session):
    r1 = _make_review(session, "r1")
    r2 = _make_review(session, "r2")
    _add_finding(session, r1, Severity.HIGH.value, FindingStatus.ACCEPTED.value)
    _add_finding(session, r1, Severity.LOW.value, FindingStatus.DISMISSED.value)
    _add_finding(session, r2, Severity.MEDIUM.value, FindingStatus.ACCEPTED.value, category="bug")

    metrics = compute_dashboard_metrics(session)
    assert metrics.total_reviews == 2
    assert metrics.total_findings == 3
    assert metrics.findings_by_severity["high"] == 1
    assert metrics.findings_by_severity["medium"] == 1
    assert metrics.findings_by_severity["low"] == 1
    assert metrics.findings_by_category["security"] == 2
    assert metrics.findings_by_category["bug"] == 1
    assert metrics.accepted_count == 2
    assert metrics.dismissed_count == 1
    assert metrics.estimated_precision == round(2 / 3, 4)


