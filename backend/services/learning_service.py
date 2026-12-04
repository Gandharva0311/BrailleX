"""Interactive Braille learning curriculum, charts, quizzes, and user progress service."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy.orm import Session

from backend.models import LearningLesson, QuizAttempt, QuizQuestion, UserProgress
from backend.services.braille_tables import (
    DIGIT_TO_BRAILLE,
    LETTER_TO_BRAILLE,
    NUMBER_INDICATOR,
    SINGLE_PUNCTUATION_TO_BRAILLE,
    braille_to_dots,
)


def get_alphabet_chart() -> list[dict]:
    """Return full Grade 1 A-Z Braille chart with dot lists and Unicode codepoints."""
    items = []
    for letter, cell in LETTER_TO_BRAILLE.items():
        dots = braille_to_dots(cell)
        items.append({
            "character": letter.upper(),
            "lowercase": letter,
            "braille": cell,
            "dots": dots,
            "dots_label": "-".join(map(str, dots)),
            "codepoint": f"U+{ord(cell):04X}",
        })
    return items


def get_numbers_chart() -> list[dict]:
    """Return Grade 1 0-9 numeric Braille combinations (with number indicator ⠼)."""
    items = []
    for digit in ["1", "2", "3", "4", "5", "6", "7", "8", "9", "0"]:
        cell = DIGIT_TO_BRAILLE[digit]
        dots = braille_to_dots(cell)
        items.append({
            "digit": digit,
            "braille_with_indicator": NUMBER_INDICATOR + cell,
            "braille_cell": cell,
            "indicator": NUMBER_INDICATOR,
            "dots": dots,
            "dots_label": "⠼ + " + "-".join(map(str, dots)),
        })
    return items


def get_punctuation_chart() -> list[dict]:
    """Return common punctuation Braille cells."""
    items = []
    seen = set()
    for sym, cell in SINGLE_PUNCTUATION_TO_BRAILLE.items():
        if len(cell) != 1 or sym in seen:
            continue
        seen.add(sym)
        dots = braille_to_dots(cell)
        items.append({
            "symbol": sym,
            "braille": cell,
            "dots": dots,
            "dots_label": "-".join(map(str, dots)),
        })
    return items


def list_lessons_with_progress(db: Session, user_id: int, category: Optional[str] = None) -> list[dict]:
    """Fetch published lessons enriched with current user's completion progress."""
    q = db.query(LearningLesson).filter(LearningLesson.is_published == True)  # noqa: E712
    if category and category != "all":
        q = q.filter(LearningLesson.category == category)
    lessons = q.order_by(LearningLesson.order_index.asc(), LearningLesson.id.asc()).all()

    progress_map = {
        p.lesson_id: p
        for p in db.query(UserProgress).filter(UserProgress.user_id == user_id).all()
    }

    result = []
    for lesson in lessons:
        prog = progress_map.get(lesson.id)
        result.append({
            "id": lesson.id,
            "slug": lesson.slug,
            "title": lesson.title,
            "category": lesson.category,
            "braille_grade": lesson.braille_grade,
            "description": lesson.description,
            "content_markdown": lesson.content_markdown,
            "examples": json.loads(lesson.examples_json or "[]"),
            "order_index": lesson.order_index,
            "completed": prog.completed if prog else False,
            "mastery_score": prog.mastery_score if prog else 0.0,
            "practice_count": prog.practice_count if prog else 0,
        })
    return result


def record_lesson_practice(db: Session, user_id: int, lesson_id: int, completed: bool = True, mastery_score: float = 100.0) -> dict:
    """Update or create user progress on a specific lesson."""
    lesson = db.query(LearningLesson).filter(LearningLesson.id == lesson_id).first()
    if not lesson:
        raise ValueError("Lesson not found.")

    prog = (
        db.query(UserProgress)
        .filter(UserProgress.user_id == user_id, UserProgress.lesson_id == lesson_id)
        .first()
    )
    now = datetime.now(timezone.utc)
    if not prog:
        prog = UserProgress(
            user_id=user_id,
            lesson_id=lesson_id,
            completed=completed,
            mastery_score=mastery_score,
            practice_count=1,
            last_practiced_at=now,
        )
        db.add(prog)
    else:
        prog.practice_count += 1
        prog.completed = prog.completed or completed
        prog.mastery_score = max(prog.mastery_score, mastery_score)
        prog.last_practiced_at = now
    db.commit()
    db.refresh(prog)
    return {
        "lesson_id": lesson_id,
        "completed": prog.completed,
        "mastery_score": prog.mastery_score,
        "practice_count": prog.practice_count,
    }


def list_quiz_questions(db: Session, category: Optional[str] = None) -> list[dict]:
    """Return quiz questions without leaking answers unless graded on submit."""
    q = db.query(QuizQuestion)
    if category and category != "all":
        q = q.filter(QuizQuestion.category == category)
    rows = q.order_by(QuizQuestion.id.asc()).all()
    return [
        {
            "id": row.id,
            "lesson_id": row.lesson_id,
            "category": row.category,
            "question_type": row.question_type,
            "prompt": row.prompt,
            "options": json.loads(row.options_json or "[]"),
            "braille_pattern": row.braille_pattern,
        }
        for row in rows
    ]


def grade_and_save_quiz(db: Session, user_id: int, category: str, answers: dict[str, str]) -> dict:
    """Grade submitted quiz answers, persist QuizAttempt and update lesson mastery."""
    if not answers:
        raise ValueError("No quiz answers were submitted.")

    q_ids = []
    for k in answers.keys():
        try:
            q_ids.append(int(k))
        except ValueError:
            continue

    questions = db.query(QuizQuestion).filter(QuizQuestion.id.in_(q_ids)).all()
    if not questions:
        raise ValueError("Submitted question IDs were not found.")

    score = 0
    breakdown = []
    for q in questions:
        submitted = (answers.get(str(q.id)) or "").strip()
        is_correct = submitted.lower() == q.correct_answer.strip().lower()
        if is_correct:
            score += 1
        breakdown.append({
            "question_id": q.id,
            "prompt": q.prompt,
            "submitted": submitted,
            "correct_answer": q.correct_answer,
            "is_correct": is_correct,
            "explanation": q.explanation,
        })

    total = len(questions)
    pct = round((score / total) * 100.0, 2)

    attempt = QuizAttempt(
        user_id=user_id,
        category=category or "all",
        score=score,
        total_questions=total,
        percentage=pct,
        answers_json=json.dumps(breakdown),
    )
    db.add(attempt)
    db.commit()
    db.refresh(attempt)

    return {
        "attempt_id": attempt.id,
        "category": attempt.category,
        "score": score,
        "total_questions": total,
        "percentage": pct,
        "breakdown": breakdown,
        "created_at": attempt.created_at.isoformat(),
    }
