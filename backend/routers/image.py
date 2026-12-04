"""Image Recognition & OCR API routes (Printed English OCR and Braille Dot Recognition)."""

from __future__ import annotations

import json
from typing import Optional
from fastapi import APIRouter, Depends, File, Form, UploadFile
from sqlalchemy.orm import Session

from backend.config import settings
from backend.database import get_db
from backend.dependencies import get_current_user
from backend.models import ImageProcessingHistory, User
from backend.services.braille_recognition import recognize_braille_image
from backend.services.ocr_service import extract_english_from_image
from backend.utils.logger import log_event
from backend.utils.security import (
    ALLOWED_IMAGE_EXTENSIONS,
    ALLOWED_IMAGE_MIMES,
    save_validated_upload,
)

router = APIRouter(prefix="/api/image", tags=["Image Recognition & OCR"])


def _parse_crop(crop_x: Optional[int], crop_y: Optional[int], crop_w: Optional[int], crop_h: Optional[int]):
    if None not in (crop_x, crop_y, crop_w, crop_h):
        return (int(crop_x), int(crop_y), int(crop_w), int(crop_h))
    return None


@router.post("/english-ocr")
async def english_image_ocr(
    file: UploadFile = File(...),
    rotate_deg: int = Form(default=0),
    denoise: bool = Form(default=True),
    threshold: bool = Form(default=True),
    crop_x: Optional[int] = Form(default=None),
    crop_y: Optional[int] = Form(default=None),
    crop_w: Optional[int] = Form(default=None),
    crop_h: Optional[int] = Form(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Extract printed English text from an uploaded image via Tesseract OCR and convert to Braille."""
    safe_orig, _, target_path, _, _ = await save_validated_upload(
        file,
        settings.UPLOADS_DIR,
        ALLOWED_IMAGE_EXTENSIONS,
        ALLOWED_IMAGE_MIMES,
    )
    crop_box = _parse_crop(crop_x, crop_y, crop_w, crop_h)
    result = extract_english_from_image(
        target_path,
        rotate_deg=rotate_deg,
        crop_box=crop_box,
        denoise=denoise,
        threshold=threshold,
    )

    rec = ImageProcessingHistory(
        user_id=current_user.id,
        original_filename=safe_orig,
        stored_path=str(target_path),
        mode="english_ocr",
        extracted_text=result.get("extracted_text", ""),
        braille_output=result.get("braille_output", ""),
        confidence_score=float(result.get("confidence", 0.0)),
        status=result.get("status", "completed"),
        error_message=None if result.get("ocr_available") else result.get("message"),
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)

    if not result.get("ocr_available"):
        log_event(db, "WARNING", "ocr_service", result.get("message", "Tesseract unavailable"), user_id=current_user.id)

    return {"record_id": rec.id, "filename": safe_orig, **result}


@router.post("/braille-recognition")
async def braille_image_recognition(
    file: UploadFile = File(...),
    rotate_deg: int = Form(default=0),
    denoise: bool = Form(default=True),
    threshold_block: int = Form(default=31),
    crop_x: Optional[int] = Form(default=None),
    crop_y: Optional[int] = Form(default=None),
    crop_w: Optional[int] = Form(default=None),
    crop_h: Optional[int] = Form(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Recognize Braille dot cells from an uploaded image and decode into English."""
    safe_orig, _, target_path, _, _ = await save_validated_upload(
        file,
        settings.UPLOADS_DIR,
        ALLOWED_IMAGE_EXTENSIONS,
        ALLOWED_IMAGE_MIMES,
    )
    crop_box = _parse_crop(crop_x, crop_y, crop_w, crop_h)
    result = recognize_braille_image(
        target_path,
        rotate_deg=rotate_deg,
        crop_box=crop_box,
        denoise=denoise,
        threshold_block=threshold_block,
    )

    rec = ImageProcessingHistory(
        user_id=current_user.id,
        original_filename=safe_orig,
        stored_path=str(target_path),
        mode="braille_recognition",
        extracted_text=result.get("english_text", ""),
        braille_output=result.get("braille_output", ""),
        confidence_score=float(result.get("confidence_score", 0.0)),
        cell_details=json.dumps(result.get("cells", [])[:300]),
        status=result.get("status", "completed"),
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)

    return {"record_id": rec.id, "filename": safe_orig, **result}


@router.get("/history")
def image_processing_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Return user's recent OCR and Braille image recognition runs."""
    rows = (
        db.query(ImageProcessingHistory)
        .filter(ImageProcessingHistory.user_id == current_user.id)
        .order_by(ImageProcessingHistory.created_at.desc())
        .limit(30)
        .all()
    )
    return {
        "items": [
            {
                "id": r.id,
                "filename": r.original_filename,
                "mode": r.mode,
                "extracted_text": r.extracted_text,
                "braille_output": r.braille_output,
                "confidence_score": r.confidence_score,
                "status": r.status,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ]
    }
