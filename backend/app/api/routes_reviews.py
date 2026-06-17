"""Review CRUD, sample loading, and Markdown export."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import desc
from sqlalchemy.orm import Session, selectinload

from app.db.session import get_session
from app.models import Review
from app.models.enums import ReviewSource, ReviewStatus
from app.schemas.finding import FindingOut
from app.schemas.review import (
    ChangedFileOut,
    ContextSnippetOut,
    ReviewCreate,
    ReviewCreateResponse,
    ReviewDetail,
    ReviewSummary,
)
from app.services.fixtures import load_sample_diff
from app.services.markdown_export import render_review_markdown
from app.services.metrics import build_review_summary
from app.workers.queue import dispatch_review

router = APIRouter(prefix="/reviews", tags=["reviews"])


@router.post("", response_model=ReviewCreateResponse, status_code=status.HTTP_201_CREATED)
def create_review(payload: ReviewCreate, session: Session = Depends(get_session)) -> ReviewCreateResponse:
    if payload.use_sample:
        diff_text = load_sample_diff()
        source = ReviewSource.SAMPLE.value
    else:
        diff_text = (payload.diff_text or "").strip()
        source = ReviewSource.PASTED.value

    if not diff_text:
        raise HTTPException(status_code=422, detail="Diff is empty.")

    review = Review(
        name=payload.name.strip(),
        repo_url=payload.repo_url,
        base_branch=payload.base_branch,
        head_branch=payload.head_branch,
        source=source,
        diff_text=diff_text,
        status=ReviewStatus.PENDING.value,
    )
    session.add(review)
    session.commit()
    session.refresh(review)

    # Kick off analysis (inline or queued, per REVIEW_EXECUTION_MODE).
    dispatch_review(review.id)

    session.refresh(review)
    return ReviewCreateResponse(id=review.id, status=review.status)


@router.get("", response_model=list[ReviewSummary])
def list_reviews(
    session: Session = Depends(get_session),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> list[ReviewSummary]:
    reviews = (
        session.query(Review)
        .order_by(desc(Review.created_at), desc(Review.id))
        .offset(offset)
        .limit(limit)
        .all()
    )
    return [build_review_summary(session, r) for r in reviews]


def _get_review_or_404(session: Session, review_id: int) -> Review:
    review = session.get(Review, review_id)
    if review is None:
        raise HTTPException(status_code=404, detail="Review not found.")
    return review


@router.get("/{review_id}", response_model=ReviewDetail)
def get_review(review_id: int, session: Session = Depends(get_session)) -> ReviewDetail:
    review = (
        session.query(Review)
        .options(
            selectinload(Review.files),
            selectinload(Review.findings),
            selectinload(Review.snippets),
        )
        .filter(Review.id == review_id)
        .one_or_none()
    )
    if review is None:
        raise HTTPException(status_code=404, detail="Review not found.")

    summary = build_review_summary(session, review)
    return ReviewDetail(
        **summary.model_dump(),
        error=review.error,
        files=[ChangedFileOut.model_validate(f) for f in review.files],
        findings=[FindingOut.model_validate(f) for f in review.findings],
        snippets=[ContextSnippetOut.model_validate(s) for s in review.snippets],
    )


@router.get("/{review_id}/status")
def get_review_status(review_id: int, session: Session = Depends(get_session)) -> dict[str, object]:
    """Lightweight endpoint for the frontend to poll."""
    review = _get_review_or_404(session, review_id)
    summary = build_review_summary(session, review)
    return {
        "id": review.id,
        "status": review.status,
        "findings_count": summary.findings_count,
        "high_severity_count": summary.high_severity_count,
        "error": review.error,
    }


@router.post("/{review_id}/rerun", response_model=ReviewCreateResponse)
def rerun_review(review_id: int, session: Session = Depends(get_session)) -> ReviewCreateResponse:
    review = _get_review_or_404(session, review_id)
    review.status = ReviewStatus.PENDING.value
    session.commit()
    dispatch_review(review.id)
    session.refresh(review)
    return ReviewCreateResponse(id=review.id, status=review.status)


@router.get("/{review_id}/export.md")
def export_review_markdown(review_id: int, session: Session = Depends(get_session)) -> Response:
    review = (
        session.query(Review)
        .options(selectinload(Review.findings))
        .filter(Review.id == review_id)
        .one_or_none()
    )
    if review is None:
        raise HTTPException(status_code=404, detail="Review not found.")
    markdown = render_review_markdown(session, review)
    return Response(
        content=markdown,
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="review-{review_id}.md"'},
    )


@router.delete("/{review_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_review(review_id: int, session: Session = Depends(get_session)) -> Response:
    review = _get_review_or_404(session, review_id)
    session.delete(review)
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


