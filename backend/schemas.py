"""Pydantic request & response schemas for BrailleX REST API."""

from __future__ import annotations

from typing import Any, Literal, Optional
from pydantic import BaseModel, Field, field_validator


# --- Authentication & Profile ---
class RegisterRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=64)
    email: str = Field(..., min_length=5, max_length=255)
    password: str = Field(..., min_length=8, max_length=128)
    full_name: str = Field(default="", max_length=120)

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str) -> str:
        val = v.strip().lower()
        if "@" not in val or "." not in val.split("@")[-1]:
            raise ValueError("Please enter a valid email address.")
        return val

    @field_validator("username")
    @classmethod
    def validate_username(cls, v: str) -> str:
        val = v.strip()
        if not val.replace("_", "").replace("-", "").isalnum():
            raise ValueError("Username may only contain letters, numbers, '-' and '_'.")
        return val


class LoginRequest(BaseModel):
    identifier: str = Field(..., min_length=3, max_length=255, description="Email or username")
    password: str = Field(..., min_length=1, max_length=128)


class ForgotPasswordRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=255)


class ResetPasswordRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=255)
    reset_token: str = Field(..., min_length=6, max_length=128)
    new_password: str = Field(..., min_length=8, max_length=128)


class ProfileUpdateRequest(BaseModel):
    full_name: Optional[str] = Field(default=None, max_length=120)
    bio: Optional[str] = Field(default=None, max_length=1000)
    accessibility_needs: Optional[str] = Field(default=None, max_length=255)
    preferred_input_mode: Optional[str] = Field(default=None, max_length=40)
    avatar_color: Optional[str] = Field(default=None, max_length=20)


# --- Translation ---
class EnglishToBrailleRequest(BaseModel):
    text: str = Field(..., max_length=50000)
    use_unicode_blank: bool = False
    save_history: bool = True
    input_type: Literal["text", "keyboard", "voice", "pdf", "image"] = "text"


class BrailleToEnglishRequest(BaseModel):
    braille: str = Field(..., max_length=50000)
    save_history: bool = True
    input_type: Literal["text", "keyboard", "voice", "pdf", "image"] = "text"


# --- Keyboard ---
class KeyboardEncodeRequest(BaseModel):
    dots: list[int] = Field(default_factory=list)


class KeyboardDecodeRequest(BaseModel):
    braille_sequence: str = Field(..., max_length=20000)
    save_history: bool = False


class NumericPadRequest(BaseModel):
    digit: str = Field(..., min_length=1, max_length=1)
    include_number_indicator: bool = False


# --- PDF ---
class PDFConvertRequest(BaseModel):
    upload_id: str = Field(..., min_length=4, max_length=128)
    selected_pages: list[int] = Field(default_factory=list)
    page_size: Literal["a4", "letter", "legal"] = "a4"
    font_size: float = Field(default=11.0, ge=7.0, le=28.0)
    margin: float = Field(default=42.0, ge=18.0, le=96.0)
    line_spacing: float = Field(default=1.5, ge=1.0, le=3.0)
    orientation: Literal["portrait", "landscape"] = "portrait"
    layout: Literal["side_by_side", "braille_only", "large_dot"] = "side_by_side"
    large_dots: bool = False
    run_async: bool = True


class PDFJobControlRequest(BaseModel):
    action: Literal["pause", "resume", "stop"]


# --- Voice & TTS ---
class VoiceCommandRequest(BaseModel):
    command_text: str = Field(..., max_length=5000)
    context_text: str = Field(default="", max_length=20000)
    previous_translation: str = Field(default="", max_length=20000)


class TTSRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=5000)
    rate: float = Field(default=1.0, ge=0.5, le=2.0)
    volume: float = Field(default=1.0, ge=0.0, le=1.0)


# --- Documents ---
class DocumentRenameRequest(BaseModel):
    display_name: str = Field(..., min_length=1, max_length=255)


# --- Learning ---
class QuizSubmitRequest(BaseModel):
    category: str = Field(default="all", max_length=40)
    answers: dict[str, str]


class LessonProgressRequest(BaseModel):
    lesson_id: int
    completed: bool = True
    mastery_score: float = Field(default=100.0, ge=0.0, le=100.0)


# --- Settings ---
class SettingsUpdateRequest(BaseModel):
    theme: Optional[Literal["light", "dark", "high-contrast"]] = None
    font_size: Optional[int] = Field(default=None, ge=12, le=28)
    language: Optional[str] = Field(default=None, max_length=20)
    speech_rate: Optional[float] = Field(default=None, ge=0.5, le=2.0)
    speech_volume: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    voice_enabled: Optional[bool] = None
    auto_speech: Optional[bool] = None
    keyboard_layout: Optional[Literal["six-dot", "numeric"]] = None
    keyboard_shortcuts_enabled: Optional[bool] = None
    offline_sync_enabled: Optional[bool] = None
    notifications_enabled: Optional[bool] = None


# --- Admin ---
class AdminUserUpdateRequest(BaseModel):
    role: Optional[Literal["user", "admin"]] = None
    is_active: Optional[bool] = None


class AdminLessonCreateRequest(BaseModel):
    slug: str = Field(..., min_length=3, max_length=100)
    title: str = Field(..., min_length=3, max_length=160)
    category: Literal["beginner", "intermediate", "advanced"]
    braille_grade: Literal["grade_1", "grade_2_intro"] = "grade_1"
    description: str = Field(..., min_length=5, max_length=1000)
    content_markdown: str = Field(..., min_length=5, max_length=10000)
    examples: list[dict[str, Any]] = Field(default_factory=list)
    order_index: int = 10
    is_published: bool = True


class AdminLessonUpdateRequest(BaseModel):
    title: Optional[str] = Field(default=None, min_length=3, max_length=160)
    category: Optional[Literal["beginner", "intermediate", "advanced"]] = None
    description: Optional[str] = Field(default=None, min_length=5, max_length=1000)
    content_markdown: Optional[str] = Field(default=None, min_length=5, max_length=10000)
    is_published: Optional[bool] = None
