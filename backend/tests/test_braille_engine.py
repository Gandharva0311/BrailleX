"""Tests for Grade 1 English <-> Braille translation engine."""

from backend.services.braille_decoder import decode_braille_to_english
from backend.services.braille_encoder import encode_english_to_braille


def test_lowercase_alphabet_roundtrip():
    text = "the quick brown fox jumps over the lazy dog"
    enc = encode_english_to_braille(text)
    assert enc.status == "success"
    assert not enc.unsupported_chars
    dec = decode_braille_to_english(enc.braille)
    assert dec.status == "success"
    assert dec.text == text


def test_uppercase_single_and_all_caps_words():
    text = "Hello NASA and BrailleX"
    enc = encode_english_to_braille(text)
    assert "⠠⠓⠑⠇⠇⠕" in enc.braille
    assert "⠠⠠⠝⠁⠎⠁" in enc.braille
    dec = decode_braille_to_english(enc.braille)
    assert dec.text == text


def test_numbers_and_letter_indicator():
    text = "Room 204 has 3a and 1,250.75 points."
    enc = encode_english_to_braille(text)
    assert enc.status == "success"
    dec = decode_braille_to_english(enc.braille)
    assert dec.text == text


def test_punctuation_and_symbols_roundtrip():
    text = 'Wait! Is (5 + 3) = 8? Yes, 100% — "great" & info@braillex.org.'
    enc = encode_english_to_braille(text)
    assert enc.status == "success"
    dec = decode_braille_to_english(enc.braille)
    assert dec.text == text


def test_multiline_and_empty_inputs():
    empty_enc = encode_english_to_braille("")
    assert empty_enc.status == "empty"
    assert empty_enc.braille == ""

    empty_dec = decode_braille_to_english("")
    assert empty_dec.status == "empty"
    assert empty_dec.text == ""

    multiline = "Line one.\nLine two 123!"
    enc = encode_english_to_braille(multiline)
    dec = decode_braille_to_english(enc.braille)
    assert dec.text == multiline


def test_unsupported_characters_are_reported_explicitly():
    text = "Hello 😀 Ω"
    enc = encode_english_to_braille(text)
    assert enc.status == "partial"
    chars = [u["char"] for u in enc.unsupported_chars]
    assert "😀" in chars
    assert "Ω" in chars
