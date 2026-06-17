"""Finding feedback (accept / dismiss / reset)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.base import utcnow
from app.db.session import get_session
from app.models import Finding
from app.models.enums import FindingStatus
from app.schemas.finding import FindingFeedback, FindingOut

router = APIRouter(prefix="/findings", tags=["findings"])


@router.post("/{finding_id}/feedback", response_model=FindingOut)
def submit_feedback(
    finding_id: int,
    payload: FindingFeedback,
    session: Session = Depends(get_session),
) -> FindingOut:
    finding = session.get(Finding, finding_id)
    if finding is None:
        raise HTTPException(status_code=404, detail="Finding not found.")

    finding.status = payload.status
    finding.reviewed_at = None if payload.status == FindingStatus.OPEN.value else utcnow()
    session.commit()
    session.refresh(finding)
    return FindingOut.model_validate(finding)


