"""Voice Assistant (BrailleX Voice) & Offline TTS API routes."""

from __future__ import annotations

from pathlib import Path
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from backend.config import settings
from backend.database import get_db
from backend.dependencies import get_current_user
from backend.models import TranslationHistory, User, VoiceHistory
from backend.schemas import TTSRequest, VoiceCommandRequest
from backend.services.speech_service import synthesize_speech_to_wav
from backend.services.voice_service import parse_and_execute_voice_command, transcribe_audio_file
from backend.utils.security import ALLOWED_AUDIO_EXTENSIONS, ensure_safe_path, save_validated_upload

router = APIRouter(prefix="/api/voice", tags=["Voice Assistant"])


@router.post("/transcribe")
async def voice_transcribe(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Transcribe uploaded audio using offline ASR when available."""
    _, _, audio_path, _, _ = await save_validated_upload(
        file,
        settings.TEMP_DIR,
        ALLOWED_AUDIO_EXTENSIONS,
    )
    try:
        res = transcribe_audio_file(audio_path)
    finally:
        audio_path.unlink(missing_ok=True)

    db.add(
        VoiceHistory(
            user_id=current_user.id,
            mode="transcribe",
            spoken_text=res.get("transcript", ""),
            response_text=res.get("message", ""),
            status="success" if res.get("success") else "unavailable",
        )
    )
    db.commit()
    return res


@router.post("/command")
def voice_command(
    payload: VoiceCommandRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Parse and execute a BrailleX Voice command."""
    prev_text = payload.previous_translation
    if not prev_text:
        last_t = (
            db.query(TranslationHistory)
            .filter(TranslationHistory.user_id == current_user.id)
            .order_by(TranslationHistory.created_at.desc())
            .first()
        )
        if last_t:
            prev_text = last_t.translated_output

    result = parse_and_execute_voice_command(
        payload.command_text,
        context_text=payload.context_text,
        previous_translation=prev_text,
    )

    if result.get("action") == "translate" and result.get("output_text"):
        db.add(
            TranslationHistory(
                user_id=current_user.id,
                original_input=result.get("input_text", payload.command_text),
                translated_output=result["output_text"],
                direction=result.get("direction", "en_to_braille"),
                input_type="voice",
                status="success",
            )
        )

    db.add(
        VoiceHistory(
            user_id=current_user.id,
            mode="command",
            spoken_text=payload.command_text,
            recognized_command=result.get("intent"),
            response_text=result.get("spoken_response", ""),
            status="success",
        )
    )
    db.commit()
    return result


@router.post("/tts")
def text_to_speech(
    payload: TTSRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Generate offline speech WAV audio via pyttsx3 (with browser fallback info)."""
    try:
        res = synthesize_speech_to_wav(payload.text, rate_multiplier=payload.rate, volume=payload.volume)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    db.add(
        VoiceHistory(
            user_id=current_user.id,
            mode="tts",
            spoken_text=payload.text[:500],
            response_text="TTS generated" if res.get("available") else res.get("error", ""),
            audio_file_path=res.get("audio_filename"),
            status="success" if res.get("available") else "fallback",
        )
    )
    db.commit()
    return res


@router.get("/audio/{filename}")
def get_tts_audio(
    filename: str,
    current_user: User = Depends(get_current_user),
):
    """Stream generated TTS WAV audio securely."""
    _ = current_user
    safe_file = ensure_safe_path(settings.GENERATED_DIR, settings.GENERATED_DIR / Path(filename).name)
    if not safe_file.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Audio file not found.")
    return FileResponse(path=str(safe_file), media_type="audio/wav", filename=safe_file.name)


@router.get("/history")
def get_voice_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Return user's speech & voice command history."""
    rows = (
        db.query(VoiceHistory)
        .filter(VoiceHistory.user_id == current_user.id)
        .order_by(VoiceHistory.created_at.desc())
        .limit(40)
        .all()
    )
    return {
        "items": [
            {
                "id": r.id,
                "mode": r.mode,
                "spoken_text": r.spoken_text,
                "recognized_command": r.recognized_command,
                "response_text": r.response_text,
                "status": r.status,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ]
    }
