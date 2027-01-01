from __future__ import annotations

import re

_ROMAN = [(1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"), (50, "L"),
          (40, "XL"), (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]


def to_roman(n):
    out = ""
    for value, sign in _ROMAN:
        while n >= value:
            out += sign
            n -= value
    return out


def from_roman(s):
    """4 for 'iv', or None if it isn't a correctly written Roman number."""
    s = s.upper()
    if not s or not re.fullmatch(r"[IVXLCDM]+", s):
        return None
    total, rest = 0, s
    for value, sign in _ROMAN:
        while rest.startswith(sign):
            total += value
            rest = rest[len(sign):]
    return total if not rest and to_roman(total) == s else None


def to_letters(n):
    """Word's letters: a to z, then aa, bb, cc."""
    return chr(65 + (n - 1) % 26) * ((n - 1) // 26 + 1)


def from_letters(s):
    s = s.upper()
    if s and s.isascii() and s.isalpha() and len(set(s)) == 1 and len(s) <= 3:
        return (len(s) - 1) * 26 + ord(s[0]) - 64
    return None
