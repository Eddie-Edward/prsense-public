"""Aggregate dashboard metrics."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_session
from app.schemas.dashboard import DashboardMetrics
from app.services.metrics import compute_dashboard_metrics

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("", response_model=DashboardMetrics)
def dashboard(session: Session = Depends(get_session)) -> DashboardMetrics:
    return compute_dashboard_metrics(session)


