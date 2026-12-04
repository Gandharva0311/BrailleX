"""Tests for Six-Dot & Numeric Braille Keyboard service."""

from backend.services.keyboard_service import (
    decode_keyboard_sequence,
    encode_dots_to_cell,
    encode_numeric_pad_digit,
)


def test_six_dot_combinations():
    a = encode_dots_to_cell([1])
    assert a["braille"] == "⠁"
    assert "Letter 'a'" in a["meaning"]

    cap = encode_dots_to_cell([6])
    assert cap["braille"] == "⠠"
    assert cap["category"] == "indicator"

    num = encode_dots_to_cell([3, 4, 5, 6])
    assert num["braille"] == "⠼"

    blank = encode_dots_to_cell([])
    assert blank["braille"] == "⠀"


def test_numeric_pad_and_sequence_decode():
    n5 = encode_numeric_pad_digit("5", include_number_indicator=True)
    assert n5["braille"] == "⠼⠑"
    decoded = decode_keyboard_sequence("⠠⠓⠊ ⠼⠃⠚⠃⠋")
    assert decoded["english"] == "Hi 2026"
    assert len(decoded["cells"]) > 0
