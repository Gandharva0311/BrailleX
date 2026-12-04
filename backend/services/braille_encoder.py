"""English-to-Braille Grade 1 translation engine.

Handles:
- Uppercase and lowercase letters (single capital indicator ⠠, word capital indicator ⠠⠠)
- Numbers 0-9 (numeric indicator ⠼, decimal/comma preservation, letter indicator ⠰ when needed)
- Punctuation and common symbols
- Spaces, tabs, and line breaks
- Explicit reporting of unsupported characters without silent corruption
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from backend.services.braille_tables import (
    CAPITAL_INDICATOR,
    DIGIT_TO_BRAILLE,
    LETTER_INDICATOR,
    LETTER_TO_BRAILLE,
    MULTI_SYMBOL_TO_BRAILLE,
    NUMBER_INDICATOR,
    SINGLE_PUNCTUATION_TO_BRAILLE,
    WORD_CAPITAL_INDICATOR,
)


@dataclass
class UnsupportedChar:
    """Represents a character that could not be encoded in Grade 1 Braille."""

    char: str
    index: int
    codepoint: str


@dataclass
class EncodeResult:
    """Result payload from encoding English text into Braille."""

    braille: str
    unsupported_chars: list[dict] = field(default_factory=list)
    status: Literal["success", "partial", "empty"] = "success"
    character_count: int = 0
    braille_cell_count: int = 0
    grade: str = "grade_1"


def _is_all_caps_word(text: str, start: int) -> tuple[bool, int]:
    """Check if `text[start:]` begins with a purely uppercase alphabetic run of length >= 2."""
    i = start
    while i < len(text) and text[i].isalpha() and text[i].isascii():
        i += 1
    run = text[start:i]
    if len(run) >= 2 and run.isupper():
        return True, i
    return False, start


def encode_english_to_braille(
    text: str,
    use_unicode_blank: bool = False,
    grade: str = "grade_1",
) -> EncodeResult:
    """Convert English text into standard Grade 1 Unicode Braille.

    Args:
        text: Input English string.
        use_unicode_blank: When True, spaces are emitted as U+2800 (⠀); otherwise standard ' '.
        grade: Braille grade ('grade_1'; reserved for future 'grade_2' support).
    """
    if grade != "grade_1":
        raise ValueError(f"Unsupported Braille grade '{grade}'. Only 'grade_1' is currently active.")

    if not text:
        return EncodeResult(braille="", status="empty", character_count=0, braille_cell_count=0)

    space_char = "\u2800" if use_unicode_blank else " "
    out: list[str] = []
    unsupported: list[dict] = []

    i = 0
    n = len(text)
    in_number_mode = False

    while i < n:
        ch = text[i]

        # 1. Whitespace & line breaks terminate numeric mode
        if ch in ("\n", "\r"):
            in_number_mode = False
            if ch == "\r" and i + 1 < n and text[i + 1] == "\n":
                out.append("\n")
                i += 2
            else:
                out.append("\n")
                i += 1
            continue

        if ch in (" ", "\t"):
            in_number_mode = False
            out.append(space_char if ch == " " else space_char * 2)
            i += 1
            continue

        # 2. Digits 0-9
        if ch.isdigit() and ch.isascii():
            if not in_number_mode:
                out.append(NUMBER_INDICATOR)
                in_number_mode = True
            out.append(DIGIT_TO_BRAILLE[ch])
            i += 1
            continue

        # 3. Decimal point / thousands comma inside numeric sequence
        if in_number_mode and ch in (".", ",") and i + 1 < n and text[i + 1].isdigit():
            out.append(SINGLE_PUNCTUATION_TO_BRAILLE[ch])
            i += 1
            continue

        # 4. Letters A-Z / a-z
        if ch.isalpha() and ch.isascii():
            # If transitioning directly from digits to letters a-j (lowercase), insert letter indicator
            if in_number_mode:
                if ch.islower() and ch in "abcdefghij":
                    out.append(LETTER_INDICATOR)
                in_number_mode = False

            if ch.isupper():
                all_caps, end_idx = _is_all_caps_word(text, i)
                if all_caps:
                    out.append(WORD_CAPITAL_INDICATOR)
                    for k in range(i, end_idx):
                        out.append(LETTER_TO_BRAILLE[text[k].lower()])
                    i = end_idx
                    continue
                out.append(CAPITAL_INDICATOR)
                out.append(LETTER_TO_BRAILLE[ch.lower()])
                i += 1
                continue

            out.append(LETTER_TO_BRAILLE[ch])
            i += 1
            continue

        # 5. Any non-numeric symbol terminates numeric mode
        in_number_mode = False

        # Smart quote opening vs closing heuristic for ASCII '"'
        if ch == '"':
            # Opening quote if at start or preceded by whitespace/opening bracket
            is_opening = i == 0 or text[i - 1] in (" ", "\n", "\t", "(", "[")
            out.append(MULTI_SYMBOL_TO_BRAILLE["“" if is_opening else "”"])
            i += 1
            continue

        if ch in SINGLE_PUNCTUATION_TO_BRAILLE:
            out.append(SINGLE_PUNCTUATION_TO_BRAILLE[ch])
            i += 1
            continue

        if ch in MULTI_SYMBOL_TO_BRAILLE:
            out.append(MULTI_SYMBOL_TO_BRAILLE[ch])
            i += 1
            continue

        # 6. Unsupported character: report explicitly rather than silently dropping or corrupting
        unsupported.append({"char": ch, "index": i, "codepoint": f"U+{ord(ch):04X}"})
        out.append(f"[{ch}]")
        i += 1

    braille_str = "".join(out)
    status: Literal["success", "partial", "empty"] = "partial" if unsupported else "success"
    return EncodeResult(
        braille=braille_str,
        unsupported_chars=unsupported,
        status=status,
        character_count=len(text),
        braille_cell_count=sum(1 for c in braille_str if 0x2800 <= ord(c) <= 0x28FF),
        grade=grade,
    )
