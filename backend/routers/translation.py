"""Two-way English <-> Grade 1 Braille translation API routes."""

from __future__ import annotations

import json
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.dependencies import get_optional_user
from backend.models import TranslationHistory, User
from backend.schemas import BrailleToEnglishRequest, EnglishToBrailleRequest
from backend.services.braille_decoder import decode_braille_to_english
from backend.services.braille_encoder import encode_english_to_braille

router = APIRouter(prefix="/api/translate", tags=["Translation"])


@router.post("/english-to-braille")
def translate_english_to_braille(
    payload: EnglishToBrailleRequest,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
) -> dict:
    """Convert English text to Grade 1 Braille and optionally save to user history."""
    if not payload.text.strip():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Input text cannot be empty.")

    result = encode_english_to_braille(payload.text, use_unicode_blank=payload.use_unicode_blank)
    history_id = None

    if current_user and payload.save_history:
        record = TranslationHistory(
            user_id=current_user.id,
            original_input=payload.text,
            translated_output=result.braille,
            direction="en_to_braille",
            input_type=payload.input_type,
            status=result.status,
            unsupported_chars=json.dumps(result.unsupported_chars),
            braille_grade=result.grade,
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        history_id = record.id

    return {
        "direction": "en_to_braille",
        "original_text": payload.text,
        "braille_output": result.braille,
        "status": result.status,
        "unsupported_chars": result.unsupported_chars,
        "character_count": result.character_count,
        "braille_cell_count": result.braille_cell_count,
        "grade": result.grade,
        "history_id": history_id,
    }


@router.post("/braille-to-english")
def translate_braille_to_english(
    payload: BrailleToEnglishRequest,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
) -> dict:
    """Decode Grade 1 Unicode Braille into English text and optionally save to user history."""
    if not payload.braille.strip():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Braille input cannot be empty.")

    result = decode_braille_to_english(payload.braille)
    history_id = None

    if current_user and payload.save_history:
        record = TranslationHistory(
            user_id=current_user.id,
            original_input=payload.braille,
            translated_output=result.text,
            direction="braille_to_en",
            input_type=payload.input_type,
            status=result.status,
            unsupported_chars=json.dumps(result.unsupported_cells),
            braille_grade=result.grade,
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        history_id = record.id

    return {
        "direction": "braille_to_en",
        "braille_input": payload.braille,
        "english_output": result.text,
        "status": result.status,
        "unsupported_cells": result.unsupported_cells,
        "cell_count": result.cell_count,
        "grade": result.grade,
        "history_id": history_id,
    }
