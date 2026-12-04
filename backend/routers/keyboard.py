"""Virtual Six-Dot and Numeric Braille keyboard API routes."""

from __future__ import annotations

import json
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.dependencies import get_optional_user
from backend.models import TranslationHistory, User
from backend.schemas import KeyboardDecodeRequest, KeyboardEncodeRequest, NumericPadRequest
from backend.services.keyboard_service import (
    decode_keyboard_sequence,
    encode_dots_to_cell,
    encode_numeric_pad_digit,
)

router = APIRouter(prefix="/api/keyboard", tags=["Braille Keyboard"])


@router.post("/encode")
def keyboard_encode(payload: KeyboardEncodeRequest) -> dict:
    """Encode pressed dots [1..6] into a Unicode Braille character and identification details."""
    try:
        return encode_dots_to_cell(payload.dots)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/decode")
def keyboard_decode(
    payload: KeyboardDecodeRequest,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
) -> dict:
    """Decode a Braille sequence entered on the virtual keyboard into English."""
    if not payload.braille_sequence:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Braille sequence cannot be empty.")

    res = decode_keyboard_sequence(payload.braille_sequence)
    if current_user and payload.save_history:
        rec = TranslationHistory(
            user_id=current_user.id,
            original_input=payload.braille_sequence,
            translated_output=res["english"],
            direction="braille_to_en",
            input_type="keyboard",
            status=res["status"],
            unsupported_chars=json.dumps(res["unsupported_cells"]),
        )
        db.add(rec)
        db.commit()
        db.refresh(rec)
        res["history_id"] = rec.id
    return res


@router.post("/numeric")
def keyboard_numeric_pad(payload: NumericPadRequest) -> dict:
    """Encode a single digit 0-9 for the Numeric Braille Keyboard."""
    try:
        return encode_numeric_pad_digit(payload.digit, payload.include_number_indicator)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
