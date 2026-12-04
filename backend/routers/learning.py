"""Braille Learning Centre API routes."""

from __future__ import annotations

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.dependencies import get_current_user
from backend.models import QuizAttempt, User
from backend.schemas import LessonProgressRequest, QuizSubmitRequest
from backend.services.learning_service import (
    get_alphabet_chart,
    get_numbers_chart,
    get_punctuation_chart,
    grade_and_save_quiz,
    list_lessons_with_progress,
    list_quiz_questions,
    record_lesson_practice,
)

router = APIRouter(prefix="/api/learning", tags=["Braille Learning"])


@router.get("/alphabet")
def get_alphabet() -> dict:
    """Return Grade 1 Braille A-Z reference chart."""
    return {"alphabet": get_alphabet_chart()}


@router.get("/numbers")
def get_numbers() -> dict:
    """Return Grade 1 Braille 0-9 number chart."""
    return {"numbers": get_numbers_chart()}


@router.get("/punctuation")
def get_punctuation() -> dict:
    """Return common Grade 1 Braille punctuation chart."""
    return {"punctuation": get_punctuation_chart()}


@router.get("/lessons")
def get_lessons(
    category: Optional[str] = Query(default="all"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """List lessons with user's completion & mastery progress."""
    lessons = list_lessons_with_progress(db, current_user.id, category=category)
    completed_count = sum(1 for l in lessons if l["completed"])
    return {
        "lessons": lessons,
        "summary": {
            "total": len(lessons),
            "completed": completed_count,
            "percent": round((completed_count / len(lessons)) * 100.0, 1) if lessons else 0.0,
        },
    }


@router.post("/progress")
def update_lesson_progress(
    payload: LessonProgressRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Mark a lesson as practiced or completed."""
    try:
        return record_lesson_practice(
            db,
            current_user.id,
            payload.lesson_id,
            completed=payload.completed,
            mastery_score=payload.mastery_score,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get("/quizzes")
def get_quizzes(
    category: Optional[str] = Query(default="all"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Return quiz questions and recent user quiz attempts."""
    questions = list_quiz_questions(db, category=category)
    attempts = (
        db.query(QuizAttempt)
        .filter(QuizAttempt.user_id == current_user.id)
        .order_by(QuizAttempt.created_at.desc())
        .limit(10)
        .all()
    )
    return {
        "questions": questions,
        "recent_attempts": [
            {
                "id": a.id,
                "category": a.category,
                "score": a.score,
                "total_questions": a.total_questions,
                "percentage": a.percentage,
                "created_at": a.created_at.isoformat(),
            }
            for a in attempts
        ],
    }


@router.post("/quiz/submit")
def submit_quiz(
    payload: QuizSubmitRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Grade quiz submission and store score attempt."""
    try:
        return grade_and_save_quiz(db, current_user.id, payload.category, payload.answers)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
