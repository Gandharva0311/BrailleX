"""Offline Text-to-Speech (pyttsx3) service generating downloadable WAV speech files."""

from __future__ import annotations

import threading
import uuid
from pathlib import Path
from typing import Optional

import pyttsx3

from backend.config import settings
from backend.utils.security import ensure_safe_path

_TTS_LOCK = threading.Lock()


def synthesize_speech_to_wav(
    text: str,
    rate_multiplier: float = 1.0,
    volume: float = 1.0,
) -> dict:
    """Synthesize spoken audio using offline pyttsx3 engine into a WAV file."""
    clean_text = (text or "").strip()
    if not clean_text:
        raise ValueError("Cannot synthesize empty text.")

    filename = f"tts_{uuid.uuid4().hex[:12]}.wav"
    out_path = ensure_safe_path(settings.GENERATED_DIR, settings.GENERATED_DIR / filename)

    try:
        with _TTS_LOCK:
            engine = pyttsx3.init()
            base_rate = engine.getProperty("rate") or 175
            target_rate = int(max(80, min(360, float(base_rate) * max(0.5, min(2.0, rate_multiplier)))))
            target_vol = max(0.0, min(1.0, float(volume)))
            engine.setProperty("rate", target_rate)
            engine.setProperty("volume", target_vol)
            engine.save_to_file(clean_text[:4000], str(out_path))
            engine.runAndWait()
            engine.stop()

        if not out_path.exists() or out_path.stat().st_size == 0:
            raise RuntimeError("TTS engine did not produce audio output.")

        return {
            "available": True,
            "audio_filename": filename,
            "audio_url": f"/api/voice/audio/{filename}",
            "engine": "pyttsx3-offline",
            "rate": target_rate,
            "volume": target_vol,
        }
    except Exception as exc:
        return {
            "available": False,
            "audio_filename": None,
            "audio_url": None,
            "engine": "browser-fallback",
            "error": str(exc),
        }
