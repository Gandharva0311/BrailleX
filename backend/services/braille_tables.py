"""Standard English Grade 1 Braille lookup tables and dot-encoding primitives.

Designed with an extensible table structure so Grade 2 contractions can be layered
on top without altering the core encoder/decoder interfaces.
"""

from __future__ import annotations

BRAILLE_UNICODE_BASE = 0x2800

# Standard 6-dot bitweights: dot 1->bit 0 ... dot 6->bit 5
DOT_TO_BIT = {1: 0x01, 2: 0x02, 3: 0x04, 4: 0x08, 5: 0x10, 6: 0x20}


def dots_to_braille(dots: list[int] | tuple[int, ...]) -> str:
    """Convert a collection of dot numbers (1..6) to a Unicode Braille character."""
    mask = 0
    for d in dots:
        if d not in DOT_TO_BIT:
            raise ValueError(f"Invalid Braille dot number: {d}. Must be between 1 and 6.")
        mask |= DOT_TO_BIT[d]
    return chr(BRAILLE_UNICODE_BASE + mask)


def braille_to_dots(char: str) -> list[int]:
    """Convert a single Unicode Braille character (U+2800..U+283F) into sorted dot numbers."""
    if not char or len(char) != 1:
        raise ValueError("Expected a single Braille character.")
    code = ord(char) - BRAILLE_UNICODE_BASE
    if code < 0 or code > 0x3F:
        raise ValueError(f"Character '{char}' is not a standard 6-dot Unicode Braille cell.")
    return [dot for dot, bit in DOT_TO_BIT.items() if code & bit]


# Special Grade 1 / UEB Indicator Cells
CAPITAL_INDICATOR = dots_to_braille((6,))          # ⠠
WORD_CAPITAL_INDICATOR = CAPITAL_INDICATOR * 2     # ⠠⠠
NUMBER_INDICATOR = dots_to_braille((3, 4, 5, 6))   # ⠼
LETTER_INDICATOR = dots_to_braille((5, 6))         # ⠰

# Letters a-z
LETTER_TO_BRAILLE: dict[str, str] = {
    "a": dots_to_braille((1,)),
    "b": dots_to_braille((1, 2)),
    "c": dots_to_braille((1, 4)),
    "d": dots_to_braille((1, 4, 5)),
    "e": dots_to_braille((1, 5)),
    "f": dots_to_braille((1, 2, 4)),
    "g": dots_to_braille((1, 2, 4, 5)),
    "h": dots_to_braille((1, 2, 5)),
    "i": dots_to_braille((2, 4)),
    "j": dots_to_braille((2, 4, 5)),
    "k": dots_to_braille((1, 3)),
    "l": dots_to_braille((1, 2, 3)),
    "m": dots_to_braille((1, 3, 4)),
    "n": dots_to_braille((1, 3, 4, 5)),
    "o": dots_to_braille((1, 3, 5)),
    "p": dots_to_braille((1, 2, 3, 4)),
    "q": dots_to_braille((1, 2, 3, 4, 5)),
    "r": dots_to_braille((1, 2, 3, 5)),
    "s": dots_to_braille((2, 3, 4)),
    "t": dots_to_braille((2, 3, 4, 5)),
    "u": dots_to_braille((1, 3, 6)),
    "v": dots_to_braille((1, 2, 3, 6)),
    "w": dots_to_braille((2, 4, 5, 6)),
    "x": dots_to_braille((1, 3, 4, 6)),
    "y": dots_to_braille((1, 3, 4, 5, 6)),
    "z": dots_to_braille((1, 3, 5, 6)),
}
BRAILLE_TO_LETTER: dict[str, str] = {v: k for k, v in LETTER_TO_BRAILLE.items()}

# Digits 0-9 (preceded by NUMBER_INDICATOR ⠼)
DIGIT_TO_BRAILLE: dict[str, str] = {
    "1": LETTER_TO_BRAILLE["a"],
    "2": LETTER_TO_BRAILLE["b"],
    "3": LETTER_TO_BRAILLE["c"],
    "4": LETTER_TO_BRAILLE["d"],
    "5": LETTER_TO_BRAILLE["e"],
    "6": LETTER_TO_BRAILLE["f"],
    "7": LETTER_TO_BRAILLE["g"],
    "8": LETTER_TO_BRAILLE["h"],
    "9": LETTER_TO_BRAILLE["i"],
    "0": LETTER_TO_BRAILLE["j"],
}
BRAILLE_TO_DIGIT: dict[str, str] = {v: k for k, v in DIGIT_TO_BRAILLE.items()}

# Single-cell punctuation
SINGLE_PUNCTUATION_TO_BRAILLE: dict[str, str] = {
    ",": dots_to_braille((2,)),           # ⠂
    ";": dots_to_braille((2, 3)),        # ⠆
    ":": dots_to_braille((2, 5)),        # ⠒
    ".": dots_to_braille((2, 5, 6)),     # ⠲
    "!": dots_to_braille((2, 3, 5)),     # ⠖
    "?": dots_to_braille((2, 3, 6)),     # ⠦
    "'": dots_to_braille((3,)),          # ⠄
    "-": dots_to_braille((3, 6)),        # ⠤
    "–": dots_to_braille((3, 6)),        # en-dash -> hyphen cell
    "—": dots_to_braille((6,)) + dots_to_braille((3, 6)),  # ⠠⠤ em-dash
}
BRAILLE_TO_SINGLE_PUNCTUATION: dict[str, str] = {
    dots_to_braille((2,)): ",",
    dots_to_braille((2, 3)): ";",
    dots_to_braille((2, 5)): ":",
    dots_to_braille((2, 5, 6)): ".",
    dots_to_braille((2, 3, 5)): "!",
    dots_to_braille((2, 3, 6)): "?",
    dots_to_braille((3,)): "'",
    dots_to_braille((3, 6)): "-",
}

# Two-cell UEB punctuation & common symbols (unambiguous multi-cell sequences)
MULTI_SYMBOL_TO_BRAILLE: dict[str, str] = {
    "(": dots_to_braille((5,)) + dots_to_braille((1, 2, 6)),        # ⠐⠣
    ")": dots_to_braille((5,)) + dots_to_braille((3, 4, 5)),        # ⠐⠜
    "[": dots_to_braille((4, 6)) + dots_to_braille((1, 2, 6)),      # ⠨⠣
    "]": dots_to_braille((4, 6)) + dots_to_braille((3, 4, 5)),      # ⠨⠜
    '"': dots_to_braille((4, 5)) + dots_to_braille((2, 3, 6)),      # ⠘⠦ (neutral double quote)
    "“": dots_to_braille((4, 5)) + dots_to_braille((2, 3, 6)),      # ⠘⠦
    "”": dots_to_braille((4, 5)) + dots_to_braille((3, 5, 6)),      # ⠘⠴
    "/": dots_to_braille((4, 5, 6)) + dots_to_braille((3, 4)),      # ⠸⠌
    "\\": dots_to_braille((4, 5, 6)) + dots_to_braille((1, 6)),     # ⠸⠡
    "@": dots_to_braille((4,)) + dots_to_braille((1,)),             # ⠈⠁
    "#": dots_to_braille((4, 5, 6)) + dots_to_braille((1, 4, 5, 6)),# ⠸⠹
    "$": dots_to_braille((4,)) + dots_to_braille((2, 3, 4)),        # ⠈⠎
    "%": dots_to_braille((4, 6)) + dots_to_braille((3, 5, 6)),      # ⠨⠴
    "&": dots_to_braille((4,)) + dots_to_braille((1, 2, 3, 4, 6)),  # ⠈⠯
    "*": dots_to_braille((5,)) + dots_to_braille((3, 5)),           # ⠐⠔
    "+": dots_to_braille((5,)) + dots_to_braille((2, 3, 5)),        # ⠐⠖
    "=": dots_to_braille((5,)) + dots_to_braille((2, 3, 5, 6)),     # ⠐⠶
    "_": dots_to_braille((4, 6)) + dots_to_braille((3, 6)),         # ⠨⠤
    "<": dots_to_braille((4,)) + dots_to_braille((1, 2, 6)),        # ⠈⠣
    ">": dots_to_braille((4,)) + dots_to_braille((3, 4, 5)),        # ⠈⠜
    "~": dots_to_braille((4,)) + dots_to_braille((3, 5)),           # ⠈⠔
}

BRAILLE_TO_MULTI_SYMBOL: dict[str, str] = {
    dots_to_braille((5,)) + dots_to_braille((1, 2, 6)): "(",
    dots_to_braille((5,)) + dots_to_braille((3, 4, 5)): ")",
    dots_to_braille((4, 6)) + dots_to_braille((1, 2, 6)): "[",
    dots_to_braille((4, 6)) + dots_to_braille((3, 4, 5)): "]",
    dots_to_braille((4, 5)) + dots_to_braille((2, 3, 6)): '"',
    dots_to_braille((4, 5)) + dots_to_braille((3, 5, 6)): '"',
    dots_to_braille((4, 5, 6)) + dots_to_braille((3, 4)): "/",
    dots_to_braille((4, 5, 6)) + dots_to_braille((1, 6)): "\\",
    dots_to_braille((4,)) + dots_to_braille((1,)): "@",
    dots_to_braille((4, 5, 6)) + dots_to_braille((1, 4, 5, 6)): "#",
    dots_to_braille((4,)) + dots_to_braille((2, 3, 4)): "$",
    dots_to_braille((4, 6)) + dots_to_braille((3, 5, 6)): "%",
    dots_to_braille((4,)) + dots_to_braille((1, 2, 3, 4, 6)): "&",
    dots_to_braille((5,)) + dots_to_braille((3, 5)): "*",
    dots_to_braille((5,)) + dots_to_braille((2, 3, 5)): "+",
    dots_to_braille((5,)) + dots_to_braille((2, 3, 5, 6)): "=",
    dots_to_braille((4, 6)) + dots_to_braille((3, 6)): "_",
    dots_to_braille((4,)) + dots_to_braille((1, 2, 6)): "<",
    dots_to_braille((4,)) + dots_to_braille((3, 4, 5)): ">",
    dots_to_braille((4,)) + dots_to_braille((3, 5)): "~",
    dots_to_braille((6,)) + dots_to_braille((3, 6)): "—",
}

# Future Grade 2 contraction extension hook (structure reserved)
GRADE_2_CONTRACTIONS: dict[str, str] = {
    "and": dots_to_braille((1, 2, 3, 4, 6)),  # ⠯
    "for": dots_to_braille((1, 2, 3, 4, 5, 6)),  # ⠿
    "of": dots_to_braille((1, 2, 3, 5, 6)),   # ⠷
    "the": dots_to_braille((2, 3, 4, 6)),     # ⠮
    "with": dots_to_braille((2, 3, 4, 5, 6)), # ⠾
}
