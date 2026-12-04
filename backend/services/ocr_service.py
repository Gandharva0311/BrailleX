"""Printed English Image OCR service using OpenCV, Pillow, and Tesseract OCR."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Optional

import cv2
import numpy as np
import pytesseract
from PIL import Image

from backend.config import settings
from backend.services.braille_encoder import encode_english_to_braille


def _resolve_tesseract_binary() -> Optional[str]:
    """Locate Tesseract OCR executable if installed locally."""
    if settings.TESSERACT_CMD and Path(settings.TESSERACT_CMD).exists():
        return settings.TESSERACT_CMD
    found = shutil.which("tesseract")
    if found:
        return found
    for candidate in (
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
        "/usr/bin/tesseract",
        "/usr/local/bin/tesseract",
    ):
        if Path(candidate).exists():
            return candidate
    return None


def preprocess_image_for_ocr(
    image_path: Path,
    rotate_deg: int = 0,
    crop_box: Optional[tuple[int, int, int, int]] = None,
    denoise: bool = True,
    threshold: bool = True,
) -> np.ndarray:
    """Load image, optionally crop/rotate, convert to grayscale, denoise, and threshold."""
    pil_img = Image.open(image_path).convert("RGB")

    if crop_box and all(v >= 0 for v in crop_box):
        x, y, w, h = crop_box
        if w > 10 and h > 10:
            pil_img = pil_img.crop((x, y, min(pil_img.width, x + w), min(pil_img.height, y + h)))

    if rotate_deg in (90, 180, 270):
        pil_img = pil_img.rotate(-rotate_deg, expand=True)

    np_img = np.array(pil_img)
    gray = cv2.cvtColor(np_img, cv2.COLOR_RGB2GRAY)

    if denoise:
        gray = cv2.medianBlur(gray, 3)

    if threshold:
        gray = cv2.adaptiveThreshold(
            gray,
            255,
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY,
            31,
            11,
        )

    return gray


def extract_english_from_image(
    image_path: Path,
    rotate_deg: int = 0,
    crop_box: Optional[tuple[int, int, int, int]] = None,
    denoise: bool = True,
    threshold: bool = True,
) -> dict:
    """Run Tesseract OCR on preprocessed printed-text image and convert extracted text to Braille."""
    tesseract_bin = _resolve_tesseract_binary()
    if not tesseract_bin:
        return {
            "ocr_available": False,
            "status": "dependency_missing",
            "extracted_text": "",
            "braille_output": "",
            "confidence": 0.0,
            "message": (
                "Tesseract OCR binary was not found on this machine. "
                "Install Tesseract OCR and optionally set BRAILLEX_TESSERACT_CMD in .env to enable printed text OCR."
            ),
        }

    pytesseract.pytesseract.tesseract_cmd = tesseract_bin
    processed = preprocess_image_for_ocr(
        image_path,
        rotate_deg=rotate_deg,
        crop_box=crop_box,
        denoise=denoise,
        threshold=threshold,
    )

    data = pytesseract.image_to_data(processed, output_type=pytesseract.Output.DICT)
    words = []
    confidences = []
    for txt, conf in zip(data.get("text", []), data.get("conf", [])):
        clean = (txt or "").strip()
        try:
            c_val = float(conf)
        except (TypeError, ValueError):
            c_val = -1.0
        if clean:
            words.append(clean)
            if c_val >= 0:
                confidences.append(c_val)

    raw_text = pytesseract.image_to_string(processed).strip()
    if not raw_text and words:
        raw_text = " ".join(words)

    avg_conf = round(sum(confidences) / len(confidences), 2) if confidences else 0.0
    encoded = encode_english_to_braille(raw_text) if raw_text else None

    return {
        "ocr_available": True,
        "status": "completed" if raw_text else "no_text_detected",
        "extracted_text": raw_text,
        "braille_output": encoded.braille if encoded else "",
        "unsupported_chars": encoded.unsupported_chars if encoded else [],
        "confidence": avg_conf,
        "message": "OCR extraction completed." if raw_text else "No readable English text detected in the image.",
    }
