"""Voice command parser & offline audio transcription service for BrailleX Voice."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Optional

import speech_recognition as sr

from backend.services.braille_decoder import decode_braille_to_english
from backend.services.braille_encoder import encode_english_to_braille


def transcribe_audio_file(audio_path: Path) -> dict:
    """Attempt offline speech-to-text transcription on an uploaded WAV/AIFF/FLAC file.

    Uses PocketSphinx if installed locally; otherwise reports honestly that offline ASR
    model packages are not installed and recommends browser Web Speech API or manual input.
    """
    recognizer = sr.Recognizer()
    try:
        with sr.AudioFile(str(audio_path)) as source:
            audio_data = recognizer.record(source)
    except Exception as exc:
        return {
            "success": False,
            "engine": "none",
            "transcript": "",
            "offline_capable": False,
            "message": f"Could not read audio file (upload uncompressed PCM WAV for offline ASR): {exc}",
        }

    # Try offline PocketSphinx first
    try:
        transcript = recognizer.recognize_sphinx(audio_data)
        return {
            "success": True,
            "engine": "pocketsphinx-offline",
            "transcript": transcript.strip(),
            "offline_capable": True,
            "message": "Transcribed offline with PocketSphinx.",
        }
    except sr.RequestError:
        return {
            "success": False,
            "engine": "unavailable",
            "transcript": "",
            "offline_capable": False,
            "message": (
                "Offline PocketSphinx ASR engine is not installed on the server. "
                "Use the browser Web Speech microphone button or type commands directly."
            ),
        }
    except sr.UnknownValueError:
        return {
            "success": False,
            "engine": "pocketsphinx-offline",
            "transcript": "",
            "offline_capable": True,
            "message": "Audio was captured, but speech could not be understood.",
        }


def parse_and_execute_voice_command(
    command_text: str,
    context_text: str = "",
    previous_translation: str = "",
) -> dict:
    """Interpret natural-language BrailleX voice commands and execute matching actions."""
    raw = (command_text or "").strip()
    lower = raw.lower()

    if not raw:
        return {
            "intent": "unknown",
            "action": "none",
            "message": "No command text provided.",
            "spoken_response": "I did not hear a command. Please try again.",
        }

    # Navigation intents
    if re.search(r"\b(open|go to|navigate to|show)\b.*\bpdf\b", lower):
        return {
            "intent": "navigate",
            "action": "navigate",
            "target_url": "/pdf_converter.html",
            "spoken_response": "Opening the PDF to Braille converter.",
            "message": "Navigating to PDF Converter.",
        }
    if re.search(r"\b(open|go to|navigate to|show)\b.*\bkeyboard\b", lower):
        return {
            "intent": "navigate",
            "action": "navigate",
            "target_url": "/keyboard.html",
            "spoken_response": "Opening the virtual six-dot Braille keyboard.",
            "message": "Navigating to Braille Keyboard.",
        }
    if re.search(r"\b(open|go to|navigate to|show)\b.*\b(learning|learn|lessons)\b", lower):
        return {
            "intent": "navigate",
            "action": "navigate",
            "target_url": "/learning.html",
            "spoken_response": "Opening the Braille Learning Centre.",
            "message": "Navigating to Learning Centre.",
        }
    if re.search(r"\b(open|go to|navigate to|show)\b.*\b(history)\b", lower):
        return {
            "intent": "navigate",
            "action": "navigate",
            "target_url": "/history.html",
            "spoken_response": "Opening translation history.",
            "message": "Navigating to Translation History.",
        }
    if re.search(r"\b(open|go to|navigate to|show)\b.*\b(dashboard|home)\b", lower):
        return {
            "intent": "navigate",
            "action": "navigate",
            "target_url": "/dashboard.html",
            "spoken_response": "Opening your dashboard.",
            "message": "Navigating to Dashboard.",
        }

    # Clear command
    if re.search(r"\b(clear|reset|erase)\b", lower):
        return {
            "intent": "clear",
            "action": "clear_text",
            "result_text": "",
            "spoken_response": "Text cleared.",
            "message": "Cleared active text.",
        }

    # Read previous translation
    if re.search(r"\bread\b.*\b(previous|last)\b", lower):
        spoken = previous_translation.strip() if previous_translation else "No previous translation is available yet."
        return {
            "intent": "read_previous",
            "action": "speak",
            "result_text": spoken,
            "spoken_response": spoken,
            "message": "Reading previous translation.",
        }

    # Read current output
    if re.search(r"\bread\b.*\b(output|result|text|aloud)\b", lower):
        spoken = context_text.strip() if context_text else "There is no output text to read yet."
        return {
            "intent": "read_output",
            "action": "speak",
            "result_text": spoken,
            "spoken_response": spoken,
            "message": "Reading output aloud.",
        }

    # Convert Braille to English
    if re.search(r"\b(braille to english|convert braille|decode braille)\b", lower):
        payload = re.sub(r"^.*?(?:braille to english|convert braille|decode braille)\s*:?\s*", "", raw, flags=re.I).strip()
        target = payload or context_text.strip()
        if not target:
            return {
                "intent": "braille_to_english",
                "action": "prompt_input",
                "spoken_response": "Please provide Braille cells to convert into English.",
                "message": "No Braille input provided.",
            }
        decoded = decode_braille_to_english(target)
        return {
            "intent": "braille_to_english",
            "action": "translate",
            "direction": "braille_to_en",
            "input_text": target,
            "output_text": decoded.text,
            "spoken_response": f"Converted to English: {decoded.text}",
            "message": "Converted Braille to English.",
        }

    # Translate English to Braille
    if re.search(r"\b(translate to braille|convert to braille|to braille|encode braille)\b", lower):
        payload = re.sub(r"^.*?(?:translate to braille|convert to braille|to braille|encode braille)\s*:?\s*", "", raw, flags=re.I).strip()
        target = payload or context_text.strip()
        if not target:
            return {
                "intent": "english_to_braille",
                "action": "prompt_input",
                "spoken_response": "Please say or type the English text you want translated into Braille.",
                "message": "No English text provided.",
            }
        encoded = encode_english_to_braille(target)
        return {
            "intent": "english_to_braille",
            "action": "translate",
            "direction": "en_to_braille",
            "input_text": target,
            "output_text": encoded.braille,
            "spoken_response": f"Translated '{target}' into {encoded.braille_cell_count} Braille cells.",
            "message": "Translated English to Braille.",
        }

    # Default fallback: treat raw utterance as English text to translate into Braille if user just spoke a phrase
    encoded = encode_english_to_braille(raw)
    return {
        "intent": "english_to_braille",
        "action": "translate",
        "direction": "en_to_braille",
        "input_text": raw,
        "output_text": encoded.braille,
        "spoken_response": f"Translated '{raw}' to Braille.",
        "message": "Translated spoken phrase to Braille.",
    }
