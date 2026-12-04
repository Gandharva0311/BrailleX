"""User Dashboard overview & usage statistics API routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.dependencies import get_current_user
from backend.models import User
from backend.services.analytics_service import get_user_dashboard_overview, get_user_statistics

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


@router.get("/overview")
def dashboard_overview(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Return user metrics, recent translations, and recent activities."""
    return get_user_dashboard_overview(db, current_user)


@router.get("/statistics")
def dashboard_statistics(
    days: int = Query(default=7, ge=3, le=30),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Return time-series usage statistics for dashboard charts."""
    return get_user_statistics(db, current_user.id, days=days)
