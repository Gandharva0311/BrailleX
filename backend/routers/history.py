"""Translation history search, filter, sort, and management routes."""

from __future__ import annotations

import json
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.dependencies import get_current_user
from backend.models import TranslationHistory, User

router = APIRouter(prefix="/api/history", tags=["Translation History"])


def _serialize_history(row: TranslationHistory) -> dict:
    return {
        "id": row.id,
        "original_input": row.original_input,
        "translated_output": row.translated_output,
        "direction": row.direction,
        "input_type": row.input_type,
        "status": row.status,
        "unsupported_chars": json.loads(row.unsupported_chars or "[]"),
        "braille_grade": row.braille_grade,
        "created_at": row.created_at.isoformat(),
    }


@router.get("")
def list_history(
    search: Optional[str] = Query(default=None),
    direction: Optional[str] = Query(default=None),
    input_type: Optional[str] = Query(default=None),
    sort: str = Query(default="desc", pattern="^(asc|desc)$"),
    limit: int = Query(default=50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """List user's translation history with search, filtering, and sorting."""
    q = db.query(TranslationHistory).filter(TranslationHistory.user_id == current_user.id)

    if direction and direction != "all":
        q = q.filter(TranslationHistory.direction == direction)
    if input_type and input_type != "all":
        q = q.filter(TranslationHistory.input_type == input_type)
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        q = q.filter(
            or_(
                TranslationHistory.original_input.ilike(pattern),
                TranslationHistory.translated_output.ilike(pattern),
            )
        )

    order_col = (
        TranslationHistory.created_at.asc()
        if sort == "asc"
        else TranslationHistory.created_at.desc()
    )
    rows = q.order_by(order_col).limit(limit).all()
    return {"items": [_serialize_history(r) for r in rows], "count": len(rows)}


@router.get("/{history_id}")
def get_history_item(
    history_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Retrieve a single translation history record owned by the current user."""
    row = (
        db.query(TranslationHistory)
        .filter(TranslationHistory.id == history_id, TranslationHistory.user_id == current_user.id)
        .first()
    )
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Translation record not found.")
    return _serialize_history(row)


@router.delete("/{history_id}")
def delete_history_item(
    history_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Delete a single translation history record."""
    row = (
        db.query(TranslationHistory)
        .filter(TranslationHistory.id == history_id, TranslationHistory.user_id == current_user.id)
        .first()
    )
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Translation record not found.")
    db.delete(row)
    db.commit()
    return {"message": "Translation record deleted.", "id": history_id}


@router.delete("")
def clear_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Clear all translation history records for the authenticated user."""
    deleted = (
        db.query(TranslationHistory)
        .filter(TranslationHistory.user_id == current_user.id)
        .delete()
    )
    db.commit()
    return {"message": f"Cleared {deleted} history record(s).", "deleted": deleted}
