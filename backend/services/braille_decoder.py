"""Braille-to-English Grade 1 state-machine decoder.

Properly interprets:
- Single capital indicator (⠠) and word capital indicator (⠠⠠)
- Numeric indicator (⠼) across digits, decimal points, and thousands separators
- Grade 1 letter indicator (⠰) breaking numeric mode before a-j
- Multi-cell symbols (e.g., ⠐⠣ -> '(', ⠘⠦ -> '"', ⠸⠌ -> '/')
- Single-cell punctuation, spaces (ASCII space and U+2800), and line breaks
- Unsupported/unrecognized Braille cells reported explicitly
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from backend.services.braille_tables import (
    BRAILLE_TO_DIGIT,
    BRAILLE_TO_LETTER,
    BRAILLE_TO_MULTI_SYMBOL,
    BRAILLE_TO_SINGLE_PUNCTUATION,
    CAPITAL_INDICATOR,
    LETTER_INDICATOR,
    NUMBER_INDICATOR,
)


@dataclass
class DecodeResult:
    """Result payload from decoding Unicode Braille into English."""

    text: str
    unsupported_cells: list[dict] = field(default_factory=list)
    status: Literal["success", "partial", "empty"] = "success"
    cell_count: int = 0
    grade: str = "grade_1"


def decode_braille_to_english(braille: str, grade: str = "grade_1") -> DecodeResult:
    """Decode standard Grade 1 Unicode Braille into English text."""
    if grade != "grade_1":
        raise ValueError(f"Unsupported Braille grade '{grade}'. Only 'grade_1' is currently active.")

    if not braille:
        return DecodeResult(text="", status="empty", cell_count=0)

    out: list[str] = []
    unsupported: list[dict] = []

    i = 0
    n = len(braille)
    cap_next = False
    cap_word = False
    number_mode = False

    while i < n:
        ch = braille[i]

        # Line breaks reset all word/number states
        if ch in ("\n", "\r"):
            cap_next = False
            cap_word = False
            number_mode = False
            if ch == "\r" and i + 1 < n and braille[i + 1] == "\n":
                out.append("\n")
                i += 2
            else:
                out.append("\n")
                i += 1
            continue

        # Spaces (both regular space and Unicode Braille blank U+2800) reset states
        if ch in (" ", "\t", "\u2800"):
            cap_next = False
            cap_word = False
            number_mode = False
            out.append(" ")
            i += 1
            continue

        # Capital indicators: ⠠⠠ (word caps) or ⠠ (single letter cap) or ⠠⠤ (em-dash)
        if ch == CAPITAL_INDICATOR:
            number_mode = False
            if i + 1 < n and braille[i + 1] == CAPITAL_INDICATOR:
                cap_word = True
                cap_next = False
                i += 2
                continue
            if i + 1 < n and braille[i : i + 2] in BRAILLE_TO_MULTI_SYMBOL:
                out.append(BRAILLE_TO_MULTI_SYMBOL[braille[i : i + 2]])
                cap_word = False
                cap_next = False
                i += 2
                continue
            cap_next = True
            i += 1
            continue

        # Number indicator ⠼
        if ch == NUMBER_INDICATOR:
            number_mode = True
            cap_next = False
            cap_word = False
            i += 1
            continue

        # Letter indicator ⠰ explicitly exits numeric/caps-word mode
        if ch == LETTER_INDICATOR:
            number_mode = False
            cap_word = False
            i += 1
            continue

        # Numeric mode handling
        if number_mode:
            if ch in BRAILLE_TO_DIGIT:
                out.append(BRAILLE_TO_DIGIT[ch])
                i += 1
                continue
            # Decimal point or comma continues numeric mode ONLY if followed by a digit cell
            if ch in BRAILLE_TO_SINGLE_PUNCTUATION and BRAILLE_TO_SINGLE_PUNCTUATION[ch] in (".", ","):
                if i + 1 < n and braille[i + 1] in BRAILLE_TO_DIGIT:
                    out.append(BRAILLE_TO_SINGLE_PUNCTUATION[ch])
                    i += 1
                    continue
            # Otherwise exit numeric mode and fall through to normal decoding
            number_mode = False

        # Multi-cell symbols (2-cell sequences)
        if i + 1 < n and braille[i : i + 2] in BRAILLE_TO_MULTI_SYMBOL:
            cap_next = False
            cap_word = False
            out.append(BRAILLE_TO_MULTI_SYMBOL[braille[i : i + 2]])
            i += 2
            continue

        # Letters
        if ch in BRAILLE_TO_LETTER:
            letter = BRAILLE_TO_LETTER[ch]
            if cap_word or cap_next:
                letter = letter.upper()
                cap_next = False
            out.append(letter)
            i += 1
            continue

        # Single-cell punctuation ends word-caps state
        if ch in BRAILLE_TO_SINGLE_PUNCTUATION:
            cap_next = False
            cap_word = False
            out.append(BRAILLE_TO_SINGLE_PUNCTUATION[ch])
            i += 1
            continue

        # Unknown Braille cell or unexpected non-Braille character
        cap_next = False
        cap_word = False
        if 0x2800 <= ord(ch) <= 0x28FF:
            unsupported.append({"cell": ch, "index": i, "codepoint": f"U+{ord(ch):04X}"})
            out.append(f"[{ch}]")
        else:
            # Pass through plain ASCII punctuation/markers if any, or mark unsupported
            unsupported.append({"cell": ch, "index": i, "codepoint": f"U+{ord(ch):04X}"})
            out.append(ch)
        i += 1

    decoded = "".join(out)
    status: Literal["success", "partial", "empty"] = "partial" if unsupported else "success"
    return DecodeResult(
        text=decoded,
        unsupported_cells=unsupported,
        status=status,
        cell_count=sum(1 for c in braille if 0x2800 <= ord(c) <= 0x28FF),
        grade=grade,
    )
