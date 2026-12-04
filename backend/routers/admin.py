"""Administrator dashboard API routes (role-protected, privacy-preserving)."""

from __future__ import annotations

import json
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.dependencies import require_admin
from backend.models import AdminActivity, LearningLesson, User
from backend.schemas import AdminLessonCreateRequest, AdminLessonUpdateRequest, AdminUserUpdateRequest
from backend.services.analytics_service import get_admin_statistics
from backend.services.ocr_service import _resolve_tesseract_binary
from backend.utils.logger import log_admin_action

router = APIRouter(prefix="/api/admin", tags=["Administration"])


@router.get("/users")
def list_users(
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    """List registered users without exposing private translation or document contents."""
    _ = admin_user
    users = db.query(User).order_by(User.created_at.desc()).all()
    return {
        "users": [
            {
                "id": u.id,
                "username": u.username,
                "email": u.email,
                "role": u.role,
                "is_active": u.is_active,
                "created_at": u.created_at.isoformat(),
                "last_login_at": u.last_login_at.isoformat() if u.last_login_at else None,
            }
            for u in users
        ]
    }


@router.put("/users/{user_id}")
def update_user_account(
    user_id: int,
    payload: AdminUserUpdateRequest,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    """Update a user's role or active status."""
    target = db.query(User).filter(User.id == user_id).first()
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    if target.id == admin_user.id and payload.is_active is False:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot deactivate your own admin account.")

    if payload.role is not None:
        target.role = payload.role
    if payload.is_active is not None:
        target.is_active = payload.is_active

    db.commit()
    db.refresh(target)
    log_admin_action(
        db,
        admin_user.id,
        "update_user",
        "user",
        str(target.id),
        f"role={target.role}, is_active={target.is_active}",
    )
    return {
        "user": {
            "id": target.id,
            "username": target.username,
            "email": target.email,
            "role": target.role,
            "is_active": target.is_active,
        }
    }


@router.get("/statistics")
def admin_statistics(
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    """Return aggregated platform statistics, recent admin activity, and application logs."""
    _ = admin_user
    stats = get_admin_statistics(db)
    activities = (
        db.query(AdminActivity).order_by(AdminActivity.created_at.desc()).limit(20).all()
    )
    stats["admin_activity"] = [
        {
            "id": a.id,
            "action": a.action,
            "target_type": a.target_type,
            "target_id": a.target_id,
            "details": a.details,
            "created_at": a.created_at.isoformat(),
        }
        for a in activities
    ]
    return stats


@router.get("/health")
def system_health(
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    """Inspect database connectivity and optional local engine availability."""
    _ = admin_user
    db_ok = False
    try:
        db.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False

    tesseract_available = _resolve_tesseract_binary() is not None
    return {
        "status": "healthy" if db_ok else "degraded",
        "database": "connected" if db_ok else "error",
        "tesseract_ocr_binary": "available" if tesseract_available else "not_installed",
        "braille_cv_pipeline": "available",
        "pdf_engine": "available",
    }


@router.get("/lessons")
def admin_list_lessons(
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    """List all educational lessons for content administration."""
    _ = admin_user
    lessons = db.query(LearningLesson).order_by(LearningLesson.order_index.asc(), LearningLesson.id.asc()).all()
    return {
        "lessons": [
            {
                "id": l.id,
                "slug": l.slug,
                "title": l.title,
                "category": l.category,
                "braille_grade": l.braille_grade,
                "description": l.description,
                "is_published": l.is_published,
            }
            for l in lessons
        ]
    }


@router.post("/lessons", status_code=status.HTTP_201_CREATED)
def admin_create_lesson(
    payload: AdminLessonCreateRequest,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    """Create a new educational Braille lesson."""
    existing = db.query(LearningLesson).filter(LearningLesson.slug == payload.slug).first()
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Lesson slug already exists.")

    lesson = LearningLesson(
        slug=payload.slug.strip().lower(),
        title=payload.title.strip(),
        category=payload.category,
        braille_grade=payload.braille_grade,
        description=payload.description.strip(),
        content_markdown=payload.content_markdown.strip(),
        examples_json=json.dumps(payload.examples),
        order_index=payload.order_index,
        is_published=payload.is_published,
    )
    db.add(lesson)
    db.commit()
    db.refresh(lesson)
    log_admin_action(db, admin_user.id, "create_lesson", "learning_lesson", str(lesson.id), lesson.title)
    return {"lesson_id": lesson.id, "title": lesson.title}


@router.put("/lessons/{lesson_id}")
def admin_update_lesson(
    lesson_id: int,
    payload: AdminLessonUpdateRequest,
    admin_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    """Update an existing learning lesson."""
    lesson = db.query(LearningLesson).filter(LearningLesson.id == lesson_id).first()
    if not lesson:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lesson not found.")

    for field in ("title", "category", "description", "content_markdown", "is_published"):
        val = getattr(payload, field)
        if val is not None:
            setattr(lesson, field, val.strip() if isinstance(val, str) else val)

    db.commit()
    log_admin_action(db, admin_user.id, "update_lesson", "learning_lesson", str(lesson.id), lesson.title)
    return {"message": "Lesson updated.", "lesson_id": lesson.id}
