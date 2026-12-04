"""SQLAlchemy ORM models for all 14 BrailleX database tables."""

from __future__ import annotations

from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()


def utc_now() -> datetime:
    """Return timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


class User(Base):
    """1. users table: Authentication credentials and role metadata."""

    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(64), unique=True, nullable=False, index=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    hashed_password = Column(String(255), nullable=False)
    role = Column(String(20), nullable=False, default="user", index=True)
    is_active = Column(Boolean, nullable=False, default=True)
    reset_token_hash = Column(String(255), nullable=True)
    reset_token_expires_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)
    last_login_at = Column(DateTime(timezone=True), nullable=True)

    profile = relationship("UserProfile", back_populates="user", uselist=False, cascade="all, delete-orphan")
    settings = relationship("UserSettings", back_populates="user", uselist=False, cascade="all, delete-orphan")
    translations = relationship("TranslationHistory", back_populates="user", cascade="all, delete-orphan")
    documents = relationship("Document", back_populates="user", cascade="all, delete-orphan")
    pdf_jobs = relationship("PDFJob", back_populates="user", cascade="all, delete-orphan")
    image_history = relationship("ImageProcessingHistory", back_populates="user", cascade="all, delete-orphan")
    voice_history = relationship("VoiceHistory", back_populates="user", cascade="all, delete-orphan")
    quiz_attempts = relationship("QuizAttempt", back_populates="user", cascade="all, delete-orphan")
    learning_progress = relationship("UserProgress", back_populates="user", cascade="all, delete-orphan")


class UserProfile(Base):
    """2. user_profiles table: Accessible profile preferences and bio."""

    __tablename__ = "user_profiles"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    full_name = Column(String(120), nullable=False, default="")
    bio = Column(Text, nullable=False, default="")
    accessibility_needs = Column(String(255), nullable=False, default="")
    preferred_input_mode = Column(String(40), nullable=False, default="text")
    avatar_color = Column(String(20), nullable=False, default="#1d4ed8")
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)

    user = relationship("User", back_populates="profile")


class UserSettings(Base):
    """3. user_settings table: Persistent UI, accessibility, speech, and offline preferences."""

    __tablename__ = "user_settings"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    theme = Column(String(30), nullable=False, default="light")
    font_size = Column(Integer, nullable=False, default=16)
    language = Column(String(20), nullable=False, default="en")
    speech_rate = Column(Float, nullable=False, default=1.0)
    speech_volume = Column(Float, nullable=False, default=1.0)
    voice_enabled = Column(Boolean, nullable=False, default=True)
    auto_speech = Column(Boolean, nullable=False, default=False)
    keyboard_layout = Column(String(30), nullable=False, default="six-dot")
    keyboard_shortcuts_enabled = Column(Boolean, nullable=False, default=True)
    offline_sync_enabled = Column(Boolean, nullable=False, default=True)
    notifications_enabled = Column(Boolean, nullable=False, default=True)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)

    user = relationship("User", back_populates="settings")


class TranslationHistory(Base):
    """4. translation_history table: Saved user translations across input channels."""

    __tablename__ = "translation_history"
    __table_args__ = (
        Index("ix_translation_history_user_created", "user_id", "created_at"),
        Index("ix_translation_history_direction", "direction"),
    )

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    original_input = Column(Text, nullable=False)
    translated_output = Column(Text, nullable=False)
    direction = Column(String(30), nullable=False)  # en_to_braille | braille_to_en
    input_type = Column(String(30), nullable=False, default="text")  # text | keyboard | voice | pdf | image
    status = Column(String(30), nullable=False, default="success")  # success | partial | error
    unsupported_chars = Column(Text, nullable=False, default="[]")
    braille_grade = Column(String(20), nullable=False, default="grade_1")
    created_at = Column(DateTime(timezone=True), nullable=False, default=utc_now, index=True)

    user = relationship("User", back_populates="translations")


class Document(Base):
    """5. documents table: Uploaded and generated documents managed in Document Library."""

    __tablename__ = "documents"
    __table_args__ = (Index("ix_documents_user_created", "user_id", "created_at"),)

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    original_filename = Column(String(255), nullable=False)
    stored_filename = Column(String(255), nullable=False)
    display_name = Column(String(255), nullable=False)
    file_type = Column(String(40), nullable=False)
    mime_type = Column(String(120), nullable=False)
    file_size = Column(Integer, nullable=False, default=0)
    storage_path = Column(String(512), nullable=False)
    converted_output_path = Column(String(512), nullable=True)
    status = Column(String(30), nullable=False, default="uploaded")
    page_count = Column(Integer, nullable=False, default=1)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)

    user = relationship("User", back_populates="documents")
    pdf_jobs = relationship("PDFJob", back_populates="document")


class PDFJob(Base):
    """6. pdf_jobs table: Page-by-page PDF-to-Braille conversion jobs with pause/resume/stop."""

    __tablename__ = "pdf_jobs"
    __table_args__ = (Index("ix_pdf_jobs_user_created", "user_id", "created_at"),)

    id = Column(String(64), primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    document_id = Column(Integer, ForeignKey("documents.id", ondelete="SET NULL"), nullable=True)
    source_filename = Column(String(255), nullable=False)
    source_path = Column(String(512), nullable=False)
    total_pages = Column(Integer, nullable=False, default=0)
    processed_pages = Column(Integer, nullable=False, default=0)
    selected_pages = Column(Text, nullable=False, default="[]")
    status = Column(String(30), nullable=False, default="pending", index=True)
    progress_percent = Column(Float, nullable=False, default=0.0)
    export_settings = Column(Text, nullable=False, default="{}")
    extracted_text = Column(Text, nullable=False, default="")
    braille_output = Column(Text, nullable=False, default="")
    output_pdf_path = Column(String(512), nullable=True)
    output_txt_path = Column(String(512), nullable=True)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)

    user = relationship("User", back_populates="pdf_jobs")
    document = relationship("Document", back_populates="pdf_jobs")


class ImageProcessingHistory(Base):
    """7. image_processing_history table: English OCR & Braille dot recognition records."""

    __tablename__ = "image_processing_history"
    __table_args__ = (Index("ix_image_history_user_created", "user_id", "created_at"),)

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    original_filename = Column(String(255), nullable=False)
    stored_path = Column(String(512), nullable=False)
    mode = Column(String(40), nullable=False)  # english_ocr | braille_recognition
    extracted_text = Column(Text, nullable=False, default="")
    braille_output = Column(Text, nullable=False, default="")
    confidence_score = Column(Float, nullable=False, default=0.0)
    cell_details = Column(Text, nullable=False, default="[]")
    status = Column(String(30), nullable=False, default="completed")
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utc_now)

    user = relationship("User", back_populates="image_history")


class VoiceHistory(Base):
    """8. voice_history table: Voice commands, transcriptions, and TTS logs."""

    __tablename__ = "voice_history"
    __table_args__ = (Index("ix_voice_history_user_created", "user_id", "created_at"),)

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    mode = Column(String(30), nullable=False)  # command | transcribe | tts
    spoken_text = Column(Text, nullable=False, default="")
    recognized_command = Column(String(120), nullable=True)
    response_text = Column(Text, nullable=False, default="")
    audio_file_path = Column(String(512), nullable=True)
    status = Column(String(30), nullable=False, default="success")
    created_at = Column(DateTime(timezone=True), nullable=False, default=utc_now)

    user = relationship("User", back_populates="voice_history")


class LearningLesson(Base):
    """9. learning_lessons table: Structured Braille curriculum across difficulty levels."""

    __tablename__ = "learning_lessons"

    id = Column(Integer, primary_key=True, index=True)
    slug = Column(String(100), unique=True, nullable=False, index=True)
    title = Column(String(160), nullable=False)
    category = Column(String(40), nullable=False, index=True)  # beginner | intermediate | advanced
    braille_grade = Column(String(30), nullable=False, default="grade_1")
    description = Column(Text, nullable=False)
    content_markdown = Column(Text, nullable=False)
    examples_json = Column(Text, nullable=False, default="[]")
    order_index = Column(Integer, nullable=False, default=0)
    is_published = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)

    questions = relationship("QuizQuestion", back_populates="lesson", cascade="all, delete-orphan")
    progress_records = relationship("UserProgress", back_populates="lesson", cascade="all, delete-orphan")


class QuizQuestion(Base):
    """10. quiz_questions table: Multiple-choice and typing quiz items."""

    __tablename__ = "quiz_questions"

    id = Column(Integer, primary_key=True, index=True)
    lesson_id = Column(Integer, ForeignKey("learning_lessons.id", ondelete="CASCADE"), nullable=True)
    category = Column(String(40), nullable=False, index=True)  # beginner | intermediate | advanced
    question_type = Column(String(30), nullable=False, default="multiple_choice")
    prompt = Column(Text, nullable=False)
    options_json = Column(Text, nullable=False, default="[]")
    correct_answer = Column(String(255), nullable=False)
    braille_pattern = Column(String(100), nullable=False, default="")
    explanation = Column(Text, nullable=False, default="")
    created_at = Column(DateTime(timezone=True), nullable=False, default=utc_now)

    lesson = relationship("LearningLesson", back_populates="questions")


class QuizAttempt(Base):
    """11. quiz_attempts table: User quiz results and score tracking."""

    __tablename__ = "quiz_attempts"
    __table_args__ = (Index("ix_quiz_attempts_user_created", "user_id", "created_at"),)

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    category = Column(String(40), nullable=False)
    score = Column(Integer, nullable=False)
    total_questions = Column(Integer, nullable=False)
    percentage = Column(Float, nullable=False)
    answers_json = Column(Text, nullable=False, default="[]")
    created_at = Column(DateTime(timezone=True), nullable=False, default=utc_now)

    user = relationship("User", back_populates="quiz_attempts")


class UserProgress(Base):
    """12. user_progress table: Per-lesson user mastery and completion tracking."""

    __tablename__ = "user_progress"
    __table_args__ = (Index("ix_user_progress_user_lesson", "user_id", "lesson_id", unique=True),)

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    lesson_id = Column(Integer, ForeignKey("learning_lessons.id", ondelete="CASCADE"), nullable=False)
    completed = Column(Boolean, nullable=False, default=False)
    mastery_score = Column(Float, nullable=False, default=0.0)
    practice_count = Column(Integer, nullable=False, default=0)
    last_practiced_at = Column(DateTime(timezone=True), nullable=False, default=utc_now)

    user = relationship("User", back_populates="learning_progress")
    lesson = relationship("LearningLesson", back_populates="progress_records")


class AdminActivity(Base):
    """13. admin_activity table: Audit trail of administrative actions."""

    __tablename__ = "admin_activity"

    id = Column(Integer, primary_key=True, index=True)
    admin_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    action = Column(String(120), nullable=False)
    target_type = Column(String(60), nullable=False, default="system")
    target_id = Column(String(64), nullable=True)
    details = Column(Text, nullable=False, default="")
    created_at = Column(DateTime(timezone=True), nullable=False, default=utc_now, index=True)


class ApplicationLog(Base):
    """14. application_logs table: Operational and error logs surfaced in Admin dashboard."""

    __tablename__ = "application_logs"

    id = Column(Integer, primary_key=True, index=True)
    level = Column(String(20), nullable=False, index=True)  # INFO | WARNING | ERROR
    module = Column(String(80), nullable=False, index=True)
    message = Column(Text, nullable=False)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    details = Column(Text, nullable=False, default="")
    created_at = Column(DateTime(timezone=True), nullable=False, default=utc_now, index=True)
