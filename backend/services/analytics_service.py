"""Dashboard and Admin analytics service computing real metrics from SQLite."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.models import (
    ApplicationLog,
    Document,
    ImageProcessingHistory,
    PDFJob,
    QuizAttempt,
    TranslationHistory,
    User,
    UserProgress,
    VoiceHistory,
)


def get_user_dashboard_overview(db: Session, user: User) -> dict:
    """Compute real usage metrics and recent activity for a user's dashboard."""
    total_translations = (
        db.query(func.count(TranslationHistory.id))
        .filter(TranslationHistory.user_id == user.id)
        .scalar()
        or 0
    )
    en_to_braille = (
        db.query(func.count(TranslationHistory.id))
        .filter(
            TranslationHistory.user_id == user.id,
            TranslationHistory.direction == "en_to_braille",
        )
        .scalar()
        or 0
    )
    braille_to_en = (
        db.query(func.count(TranslationHistory.id))
        .filter(
            TranslationHistory.user_id == user.id,
            TranslationHistory.direction == "braille_to_en",
        )
        .scalar()
        or 0
    )
    documents_processed = (
        db.query(func.count(Document.id)).filter(Document.user_id == user.id).scalar() or 0
    ) + (
        db.query(func.count(PDFJob.id)).filter(PDFJob.user_id == user.id).scalar() or 0
    )
    voice_interactions = (
        db.query(func.count(VoiceHistory.id)).filter(VoiceHistory.user_id == user.id).scalar() or 0
    )
    image_scans = (
        db.query(func.count(ImageProcessingHistory.id))
        .filter(ImageProcessingHistory.user_id == user.id)
        .scalar()
        or 0
    )
    lessons_completed = (
        db.query(func.count(UserProgress.id))
        .filter(UserProgress.user_id == user.id, UserProgress.completed == True)  # noqa: E712
        .scalar()
        or 0
    )

    recent_translations = (
        db.query(TranslationHistory)
        .filter(TranslationHistory.user_id == user.id)
        .order_by(TranslationHistory.created_at.desc())
        .limit(6)
        .all()
    )

    recent_activities = []
    for t in recent_translations[:4]:
        direction_label = "English → Braille" if t.direction == "en_to_braille" else "Braille → English"
        recent_activities.append({
            "type": "translation",
            "title": f"{direction_label} ({t.input_type})",
            "preview": t.original_input[:60],
            "timestamp": t.created_at.isoformat(),
        })

    recent_docs = (
        db.query(Document)
        .filter(Document.user_id == user.id)
        .order_by(Document.created_at.desc())
        .limit(3)
        .all()
    )
    for d in recent_docs:
        recent_activities.append({
            "type": "document",
            "title": f"Document: {d.display_name}",
            "preview": f"Status: {d.status}",
            "timestamp": d.created_at.isoformat(),
        })

    recent_activities.sort(key=lambda x: x["timestamp"], reverse=True)

    return {
        "user": {
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "role": user.role,
            "full_name": user.profile.full_name if user.profile else user.username,
        },
        "metrics": {
            "total_translations": total_translations,
            "en_to_braille": en_to_braille,
            "braille_to_en": braille_to_en,
            "documents_processed": documents_processed,
            "voice_interactions": voice_interactions,
            "image_scans": image_scans,
            "lessons_completed": lessons_completed,
        },
        "recent_translations": [
            {
                "id": t.id,
                "original_input": t.original_input[:120],
                "translated_output": t.translated_output[:120],
                "direction": t.direction,
                "input_type": t.input_type,
                "status": t.status,
                "created_at": t.created_at.isoformat(),
            }
            for t in recent_translations
        ],
        "recent_activities": recent_activities[:8],
    }


def get_user_statistics(db: Session, user_id: int, days: int = 7) -> dict:
    """Return 7-day daily breakdown and feature distribution for charts."""
    today = datetime.now(timezone.utc).date()
    day_keys = [(today - timedelta(days=offset)).isoformat() for offset in range(days - 1, -1, -1)]
    daily_en = {k: 0 for k in day_keys}
    daily_br = {k: 0 for k in day_keys}

    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    rows = (
        db.query(TranslationHistory)
        .filter(TranslationHistory.user_id == user_id, TranslationHistory.created_at >= cutoff)
        .all()
    )
    for r in rows:
        d_str = r.created_at.date().isoformat()
        if d_str in daily_en:
            if r.direction == "en_to_braille":
                daily_en[d_str] += 1
            else:
                daily_br[d_str] += 1

    quiz_avg = (
        db.query(func.avg(QuizAttempt.percentage))
        .filter(QuizAttempt.user_id == user_id)
        .scalar()
    )

    return {
        "labels": day_keys,
        "en_to_braille_series": [daily_en[k] for k in day_keys],
        "braille_to_en_series": [daily_br[k] for k in day_keys],
        "by_input_type": {
            "text": db.query(func.count(TranslationHistory.id)).filter(TranslationHistory.user_id == user_id, TranslationHistory.input_type == "text").scalar() or 0,
            "keyboard": db.query(func.count(TranslationHistory.id)).filter(TranslationHistory.user_id == user_id, TranslationHistory.input_type == "keyboard").scalar() or 0,
            "voice": db.query(func.count(TranslationHistory.id)).filter(TranslationHistory.user_id == user_id, TranslationHistory.input_type == "voice").scalar() or 0,
            "pdf": db.query(func.count(PDFJob.id)).filter(PDFJob.user_id == user_id).scalar() or 0,
            "image": db.query(func.count(ImageProcessingHistory.id)).filter(ImageProcessingHistory.user_id == user_id).scalar() or 0,
        },
        "quiz_average_percent": round(float(quiz_avg or 0.0), 1),
    }


def get_admin_statistics(db: Session) -> dict:
    """Aggregated platform metrics for administrators (privacy-preserving: no raw user text)."""
    total_users = db.query(func.count(User.id)).scalar() or 0
    active_users = db.query(func.count(User.id)).filter(User.is_active == True).scalar() or 0  # noqa: E712
    total_translations = db.query(func.count(TranslationHistory.id)).scalar() or 0
    total_pdf_jobs = db.query(func.count(PDFJob.id)).scalar() or 0
    total_documents = db.query(func.count(Document.id)).scalar() or 0
    total_image_ops = db.query(func.count(ImageProcessingHistory.id)).scalar() or 0
    total_voice_ops = db.query(func.count(VoiceHistory.id)).scalar() or 0
    error_count = db.query(func.count(ApplicationLog.id)).filter(ApplicationLog.level == "ERROR").scalar() or 0

    recent_logs = (
        db.query(ApplicationLog)
        .order_by(ApplicationLog.created_at.desc())
        .limit(20)
        .all()
    )

    return {
        "totals": {
            "total_users": total_users,
            "active_users": active_users,
            "total_translations": total_translations,
            "pdf_conversions": total_pdf_jobs,
            "documents_stored": total_documents,
            "image_processing_count": total_image_ops,
            "voice_usage_count": total_voice_ops,
            "error_logs_count": error_count,
        },
        "recent_logs": [
            {
                "id": log.id,
                "level": log.level,
                "module": log.module,
                "message": log.message,
                "created_at": log.created_at.isoformat(),
            }
            for log in recent_logs
        ],
    }
