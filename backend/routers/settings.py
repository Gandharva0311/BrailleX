"""Persistent user preferences and accessibility settings API routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.dependencies import get_current_user
from backend.models import User, UserSettings
from backend.schemas import SettingsUpdateRequest

router = APIRouter(prefix="/api/settings", tags=["Settings"])


def _serialize_settings(s: UserSettings) -> dict:
    return {
        "theme": s.theme,
        "font_size": s.font_size,
        "language": s.language,
        "speech_rate": s.speech_rate,
        "speech_volume": s.speech_volume,
        "voice_enabled": s.voice_enabled,
        "auto_speech": s.auto_speech,
        "keyboard_layout": s.keyboard_layout,
        "keyboard_shortcuts_enabled": s.keyboard_shortcuts_enabled,
        "offline_sync_enabled": s.offline_sync_enabled,
        "notifications_enabled": s.notifications_enabled,
        "updated_at": s.updated_at.isoformat(),
    }


@router.get("")
def get_settings(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Fetch user's saved accessibility and application preferences."""
    s = current_user.settings
    if not s:
        s = UserSettings(user_id=current_user.id)
        db.add(s)
        db.commit()
        db.refresh(s)
    return {"settings": _serialize_settings(s)}


@router.put("")
def update_settings(
    payload: SettingsUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Persist updated user settings."""
    s = current_user.settings
    if not s:
        s = UserSettings(user_id=current_user.id)
        db.add(s)

    for field in (
        "theme",
        "font_size",
        "language",
        "speech_rate",
        "speech_volume",
        "voice_enabled",
        "auto_speech",
        "keyboard_layout",
        "keyboard_shortcuts_enabled",
        "offline_sync_enabled",
        "notifications_enabled",
    ):
        val = getattr(payload, field)
        if val is not None:
            setattr(s, field, val)

    db.commit()
    db.refresh(s)
    return {"message": "Settings saved.", "settings": _serialize_settings(s)}
