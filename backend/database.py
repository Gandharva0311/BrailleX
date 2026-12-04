"""Database engine, session lifecycle, automatic initialization, and schema migration helpers."""

from __future__ import annotations

import json
from typing import Generator
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import Session, sessionmaker

from backend.config import settings
from backend.models import Base, LearningLesson, QuizQuestion, User, UserProfile, UserSettings
from backend.utils.security import hash_password

connect_args = {"check_same_thread": False} if settings.DATABASE_URL.startswith("sqlite") else {}

engine = create_engine(
    settings.DATABASE_URL,
    connect_args=connect_args,
    pool_pre_ping=True,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a scoped database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def apply_migrations() -> None:
    """Lightweight schema migration runner for SQLite upgrades without data loss."""
    inspector = inspect(engine)
    existing_tables = set(inspector.get_table_names())
    # Create any missing tables first
    Base.metadata.create_all(bind=engine)

    # Ensure migration tracking table exists and records schema version
    with engine.begin() as conn:
        conn.execute(
            text(
                "CREATE TABLE IF NOT EXISTS schema_migrations ("
                "version INTEGER PRIMARY KEY, "
                "description TEXT NOT NULL, "
                "applied_at DATETIME DEFAULT CURRENT_TIMESTAMP)"
            )
        )
        row = conn.execute(text("SELECT MAX(version) FROM schema_migrations")).fetchone()
        current_version = row[0] if row and row[0] is not None else 0
        if current_version < 1:
            conn.execute(
                text("INSERT INTO schema_migrations (version, description) VALUES (1, 'Initial 14-table BrailleX schema')")
            )
        # Future incremental column migrations can check `existing_tables` and `current_version`.
        _ = existing_tables


def seed_learning_content(db: Session) -> None:
    """Populate default Grade 1 & Grade 2 educational lessons and quiz questions if empty."""
    if db.query(LearningLesson).count() > 0:
        return

    lessons_data = [
        {
            "slug": "six-dot-braille-cell",
            "title": "Understanding the Six-Dot Braille Cell",
            "category": "beginner",
            "braille_grade": "grade_1",
            "order_index": 1,
            "description": "Learn how dots 1 through 6 are arranged in two vertical columns to form every Braille character.",
            "content_markdown": (
                "A standard Braille cell consists of 6 dot positions arranged in 2 columns of 3 dots each.\n\n"
                "- Left column (top to bottom): Dot 1, Dot 2, Dot 3.\n"
                "- Right column (top to bottom): Dot 4, Dot 5, Dot 6.\n\n"
                "There are 64 possible dot combinations (including the blank space). "
                "Unicode represents Braille patterns in the block U+2800 to U+283F."
            ),
            "examples_json": json.dumps([
                {"label": "Dot 1 (a)", "braille": "⠁", "dots": [1]},
                {"label": "Dots 1-2 (b)", "braille": "⠃", "dots": [1, 2]},
                {"label": "Dots 1-4 (c)", "braille": "⠉", "dots": [1, 4]},
                {"label": "Dots 1-2-3-4-5-6 (Full Cell)", "braille": "⠿", "dots": [1, 2, 3, 4, 5, 6]},
            ]),
        },
        {
            "slug": "alphabet-a-to-j",
            "title": "First Ten Letters: A through J",
            "category": "beginner",
            "braille_grade": "grade_1",
            "order_index": 2,
            "description": "Master the foundational ten letters (A–J) which only use the upper four dots (1, 2, 4, 5).",
            "content_markdown": (
                "Louis Braille designed the alphabet logically in decades. The first ten letters A through J "
                "use only the top four dots (1, 2, 4, 5). Every later group builds directly on these shapes!"
            ),
            "examples_json": json.dumps([
                {"label": "a", "braille": "⠁", "dots": [1]},
                {"label": "b", "braille": "⠃", "dots": [1, 2]},
                {"label": "c", "braille": "⠉", "dots": [1, 4]},
                {"label": "d", "braille": "⠙", "dots": [1, 4, 5]},
                {"label": "e", "braille": "⠑", "dots": [1, 5]},
                {"label": "f", "braille": "⠋", "dots": [1, 2, 4]},
                {"label": "g", "braille": "⠛", "dots": [1, 2, 4, 5]},
                {"label": "h", "braille": "⠓", "dots": [1, 2, 5]},
                {"label": "i", "braille": "⠊", "dots": [2, 4]},
                {"label": "j", "braille": "⠚", "dots": [2, 4, 5]},
            ]),
        },
        {
            "slug": "alphabet-k-to-z",
            "title": "Letters K through Z",
            "category": "beginner",
            "braille_grade": "grade_1",
            "order_index": 3,
            "description": "See how K–T add Dot 3 to A–J, and U–Z add Dots 3 and 6 (with W as the special historical case).",
            "content_markdown": (
                "- Letters K–T are identical to A–J plus **Dot 3**.\n"
                "- Letters U, V, X, Y, Z are identical to A–E plus **Dots 3 and 6**.\n"
                "- **W** (`⠺`, dots 2-4-5-6) was added later because French did not originally use W."
            ),
            "examples_json": json.dumps([
                {"label": "k (a + dot 3)", "braille": "⠅", "dots": [1, 3]},
                {"label": "l (b + dot 3)", "braille": "⠇", "dots": [1, 2, 3]},
                {"label": "u (a + dots 3,6)", "braille": "⠥", "dots": [1, 3, 6]},
                {"label": "w (dots 2,4,5,6)", "braille": "⠺", "dots": [2, 4, 5, 6]},
                {"label": "z (e + dots 3,6)", "braille": "⠵", "dots": [1, 3, 5, 6]},
            ]),
        },
        {
            "slug": "numbers-and-capitalization",
            "title": "Numbers and Capitalization Indicators",
            "category": "intermediate",
            "braille_grade": "grade_1",
            "order_index": 4,
            "description": "Learn how the Number Sign (⠼) and Capital Sign (⠠) change the meaning of following cells.",
            "content_markdown": (
                "Grade 1 Braille uses special prefix indicators:\n\n"
                "- **Capital Indicator (`⠠`, dot 6)**: Capitalizes the immediately following letter (`⠠⠁` = `A`).\n"
                "- **Double Capital Indicator (`⠠⠠`)**: Marks an entire word in uppercase (`⠠⠠⠓⠊` = `HI`).\n"
                "- **Number Indicator (`⠼`, dots 3-4-5-6)**: Switches A–J into digits 1–0 (`⠼⠁⠃⠉` = `123`). "
                "Numeric mode continues until a space or non-numeric punctuation."
            ),
            "examples_json": json.dumps([
                {"label": "Capital A", "braille": "⠠⠁", "dots": [6]},
                {"label": "ALL CAPS: CAT", "braille": "⠠⠠⠉⠁⠞", "dots": [6]},
                {"label": "Number 1", "braille": "⠼⠁", "dots": [3, 4, 5, 6]},
                {"label": "Number 2026", "braille": "⠼⠃⠚⠃⠋", "dots": [3, 4, 5, 6]},
            ]),
        },
        {
            "slug": "punctuation-and-formatting",
            "title": "Common Punctuation & Symbols",
            "category": "intermediate",
            "braille_grade": "grade_1",
            "order_index": 5,
            "description": "Practice lower-cell punctuation signs: period, comma, question mark, exclamation, and quotes.",
            "content_markdown": (
                "Most English Braille punctuation signs use the **lower four dots** (2, 3, 5, 6):\n\n"
                "- Comma `,`: `⠂` (dot 2)\n"
                "- Semicolon `;`: `⠆` (dots 2, 3)\n"
                "- Colon `:`: `⠒` (dots 2, 5)\n"
                "- Period `.`: `⠲` (dots 2, 5, 6)\n"
                "- Question mark `?`: `⠦` (dots 2, 3, 6)\n"
                "- Exclamation `!`: `⠖` (dots 2, 3, 5)"
            ),
            "examples_json": json.dumps([
                {"label": "Period (.)", "braille": "⠲", "dots": [2, 5, 6]},
                {"label": "Comma (,)", "braille": "⠂", "dots": [2]},
                {"label": "Question (?)", "braille": "⠦", "dots": [2, 3, 6]},
                {"label": "Exclamation (!)", "braille": "⠖", "dots": [2, 3, 5]},
            ]),
        },
        {
            "slug": "grade-1-vs-grade-2-braille",
            "title": "Grade 1 vs Grade 2 Braille Explained",
            "category": "advanced",
            "braille_grade": "grade_2_intro",
            "order_index": 6,
            "description": "Understand uncontracted (Grade 1) vs contracted (Grade 2) Braille and when each is used.",
            "content_markdown": (
                "**Grade 1 Braille (Uncontracted)** maps every letter, digit, and punctuation mark one-to-one "
                "(plus capital and numeric indicators). It is ideal for beginners, exact spelling, labels, and learning.\n\n"
                "**Grade 2 Braille (Contracted)** introduces 180+ contractions and short-form words (for example, "
                "`⠃` alone can mean 'but', `⠉` 'can', `⠯` 'and', `⠹` 'th') to reduce physical page bulk and speed up reading.\n\n"
                "BrailleX uses strict **Grade 1 Braille** for accurate deterministic communication, with a modular "
                "translation architecture ready for future Grade 2 contraction rules."
            ),
            "examples_json": json.dumps([
                {"label": "Grade 1: 'and'", "braille": "⠁⠝⠙", "dots": [1]},
                {"label": "Grade 2 contraction: 'and'", "braille": "⠯", "dots": [1, 2, 3, 4, 6]},
                {"label": "Grade 1: 'the'", "braille": "⠞⠓⠑", "dots": [2, 3, 4, 5]},
                {"label": "Grade 2 contraction: 'the'", "braille": "⠮", "dots": [2, 3, 4, 6]},
            ]),
        },
    ]

    created_lessons = {}
    for item in lessons_data:
        lesson = LearningLesson(**item)
        db.add(lesson)
        db.flush()
        created_lessons[item["slug"]] = lesson.id

    questions_data = [
        {
            "lesson_id": created_lessons["six-dot-braille-cell"],
            "category": "beginner",
            "question_type": "multiple_choice",
            "prompt": "Which dots are in the LEFT column of a standard 6-dot Braille cell (top to bottom)?",
            "options_json": json.dumps(["Dots 1, 2, 3", "Dots 4, 5, 6", "Dots 1, 3, 5", "Dots 2, 4, 6"]),
            "correct_answer": "Dots 1, 2, 3",
            "braille_pattern": "⠇",
            "explanation": "Dots 1, 2, and 3 form the left vertical column; dots 4, 5, and 6 form the right vertical column.",
        },
        {
            "lesson_id": created_lessons["alphabet-a-to-j"],
            "category": "beginner",
            "question_type": "multiple_choice",
            "prompt": "Which English letter corresponds to the Braille character ⠙ (dots 1-4-5)?",
            "options_json": json.dumps(["b", "c", "d", "f"]),
            "correct_answer": "d",
            "braille_pattern": "⠙",
            "explanation": "Dots 1, 4, and 5 represent the letter 'd'.",
        },
        {
            "lesson_id": created_lessons["alphabet-k-to-z"],
            "category": "beginner",
            "question_type": "multiple_choice",
            "prompt": "How is the letter 'k' (⠅) formed from the letter 'a' (⠁)?",
            "options_json": json.dumps(["Add Dot 3", "Add Dot 6", "Add Dots 3 and 6", "Add Dot 4"]),
            "correct_answer": "Add Dot 3",
            "braille_pattern": "⠅",
            "explanation": "Letters K through T add Dot 3 to the patterns of A through J.",
        },
        {
            "lesson_id": created_lessons["numbers-and-capitalization"],
            "category": "intermediate",
            "question_type": "multiple_choice",
            "prompt": "What does the Braille sequence ⠼⠃⠑ represent in English?",
            "options_json": json.dumps(["be", "25", "BE", "35"]),
            "correct_answer": "25",
            "braille_pattern": "⠼⠃⠑",
            "explanation": "The number indicator ⠼ turns ⠃ (b) into 2 and ⠑ (e) into 5, giving 25.",
        },
        {
            "lesson_id": created_lessons["numbers-and-capitalization"],
            "category": "intermediate",
            "question_type": "typing",
            "prompt": "Type the English word represented by ⠠⠓⠊ (notice the single capital sign ⠠):",
            "options_json": json.dumps([]),
            "correct_answer": "Hi",
            "braille_pattern": "⠠⠓⠊",
            "explanation": "⠠ capitalizes the first letter 'h' to 'H', followed by lowercase 'i'.",
        },
        {
            "lesson_id": created_lessons["punctuation-and-formatting"],
            "category": "intermediate",
            "question_type": "multiple_choice",
            "prompt": "Which Braille cell represents a period (.)?",
            "options_json": json.dumps(["⠂", "⠲", "⠦", "⠖"]),
            "correct_answer": "⠲",
            "braille_pattern": "⠲",
            "explanation": "Dots 2, 5, 6 (⠲) represent the period in English Grade 1 Braille.",
        },
        {
            "lesson_id": created_lessons["grade-1-vs-grade-2-braille"],
            "category": "advanced",
            "question_type": "multiple_choice",
            "prompt": "What is the key difference between Grade 1 and Grade 2 Braille?",
            "options_json": json.dumps([
                "Grade 1 uses letter-by-letter spelling; Grade 2 adds contractions and short-form words",
                "Grade 1 only supports numbers; Grade 2 supports letters",
                "Grade 2 uses 8 dots instead of 6 dots",
                "Grade 1 has no punctuation indicators",
            ]),
            "correct_answer": "Grade 1 uses letter-by-letter spelling; Grade 2 adds contractions and short-form words",
            "braille_pattern": "⠯",
            "explanation": "Grade 1 is uncontracted (1-to-1 letters), while Grade 2 uses contractions to save space and speed reading.",
        },
        {
            "lesson_id": created_lessons["grade-1-vs-grade-2-braille"],
            "category": "advanced",
            "question_type": "typing",
            "prompt": "Decode the full Grade 1 Braille phrase: ⠠⠃⠗⠁⠊⠇⠇⠑",
            "options_json": json.dumps([]),
            "correct_answer": "Braille",
            "braille_pattern": "⠠⠃⠗⠁⠊⠇⠇⠑",
            "explanation": "⠠ + b + r + a + i + l + l + e = 'Braille'.",
        },
    ]

    for q in questions_data:
        db.add(QuizQuestion(**q))

    db.commit()


def seed_optional_admin(db: Session) -> None:
    """Create initial admin user ONLY if explicitly configured via BRAILLEX_DEFAULT_ADMIN_PASSWORD."""
    if not settings.DEFAULT_ADMIN_PASSWORD:
        return
    existing = db.query(User).filter(User.email == settings.DEFAULT_ADMIN_EMAIL).first()
    if existing:
        return
    admin_user = User(
        username="admin",
        email=settings.DEFAULT_ADMIN_EMAIL,
        hashed_password=hash_password(settings.DEFAULT_ADMIN_PASSWORD),
        role="admin",
        is_active=True,
    )
    db.add(admin_user)
    db.flush()
    db.add(UserProfile(user_id=admin_user.id, full_name="BrailleX Administrator"))
    db.add(UserSettings(user_id=admin_user.id))
    db.commit()


def init_db() -> None:
    """Run migrations and seed initial learning data on startup."""
    settings.ensure_directories()
    apply_migrations()
    db = SessionLocal()
    try:
        seed_learning_content(db)
        seed_optional_admin(db)
    finally:
        db.close()
