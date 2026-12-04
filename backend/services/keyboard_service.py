"""Virtual Six-Dot & Numeric Braille keyboard encoding/decoding service."""

from __future__ import annotations

from backend.services.braille_decoder import decode_braille_to_english
from backend.services.braille_tables import (
    BRAILLE_TO_DIGIT,
    BRAILLE_TO_LETTER,
    BRAILLE_TO_SINGLE_PUNCTUATION,
    CAPITAL_INDICATOR,
    DIGIT_TO_BRAILLE,
    LETTER_INDICATOR,
    NUMBER_INDICATOR,
    braille_to_dots,
    dots_to_braille,
)


def encode_dots_to_cell(dots: list[int]) -> dict:
    """Convert a list of pressed dots [1..6] into a Unicode Braille cell and identification info."""
    unique_dots = sorted({int(d) for d in dots})
    cell = dots_to_braille(unique_dots)
    codepoint = f"U+{ord(cell):04X}"

    meaning = "Blank cell"
    category = "space"
    if cell == CAPITAL_INDICATOR:
        meaning = "Capital Indicator"
        category = "indicator"
    elif cell == NUMBER_INDICATOR:
        meaning = "Number Indicator"
        category = "indicator"
    elif cell == LETTER_INDICATOR:
        meaning = "Letter Indicator"
        category = "indicator"
    elif cell in BRAILLE_TO_LETTER:
        letter = BRAILLE_TO_LETTER[cell]
        digit_hint = f" (or digit '{BRAILLE_TO_DIGIT[cell]}' after ⠼)" if cell in BRAILLE_TO_DIGIT else ""
        meaning = f"Letter '{letter}'{digit_hint}"
        category = "letter"
    elif cell in BRAILLE_TO_SINGLE_PUNCTUATION:
        meaning = f"Punctuation '{BRAILLE_TO_SINGLE_PUNCTUATION[cell]}'"
        category = "punctuation"
    elif unique_dots:
        meaning = f"Custom dot pattern ({'-'.join(map(str, unique_dots))})"
        category = "pattern"

    return {
        "dots": unique_dots,
        "braille": cell,
        "codepoint": codepoint,
        "meaning": meaning,
        "category": category,
    }


def decode_keyboard_sequence(braille_sequence: str) -> dict:
    """Decode a sequence entered on the virtual 6-dot or numeric Braille keyboard."""
    result = decode_braille_to_english(braille_sequence)
    cells_info = []
    for ch in braille_sequence:
        if 0x2800 <= ord(ch) <= 0x28FF:
            cells_info.append({"braille": ch, "dots": braille_to_dots(ch)})
        elif ch == " ":
            cells_info.append({"braille": " ", "dots": []})
    return {
        "braille": braille_sequence,
        "english": result.text,
        "status": result.status,
        "unsupported_cells": result.unsupported_cells,
        "cells": cells_info,
    }


def encode_numeric_pad_digit(digit: str, include_number_indicator: bool = False) -> dict:
    """Encode a digit 0-9 into its Braille dot pattern (with optional ⠼ prefix)."""
    if digit not in DIGIT_TO_BRAILLE:
        raise ValueError("Digit must be a single character from '0' to '9'.")
    cell = DIGIT_TO_BRAILLE[digit]
    braille = (NUMBER_INDICATOR + cell) if include_number_indicator else cell
    return {
        "digit": digit,
        "braille": braille,
        "cell": cell,
        "dots": braille_to_dots(cell),
        "number_indicator": NUMBER_INDICATOR,
    }
