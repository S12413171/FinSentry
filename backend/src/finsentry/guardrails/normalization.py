"""Bounded deterministic text normalization."""

import unicodedata

MAX_INPUT_LENGTH = 20000
ZERO_WIDTH = {"\u200b", "\u200c", "\u200d", "\ufeff", "\u2060"}


def normalize_text(text: str) -> tuple[str, list[int]]:
    if len(text) > MAX_INPUT_LENGTH:
        raise ValueError("input exceeds maximum length")

    chars: list[str] = []
    offsets: list[int] = []
    previous_whitespace = False

    for index, raw_char in enumerate(text):
        if raw_char in ZERO_WIDTH:
            continue

        normalized_char = unicodedata.normalize("NFKC", raw_char)
        if len(normalized_char) != 1:
            normalized_char = normalized_char[0]

        code = ord(normalized_char)
        if 0xFF10 <= code <= 0xFF19:
            normalized_char = chr(code - 0xFF10 + ord("0"))

        if normalized_char.isspace():
            if previous_whitespace:
                continue
            normalized_char = " "
            previous_whitespace = True
        else:
            previous_whitespace = False

        chars.append(normalized_char.lower())
        offsets.append(index)

    return "".join(chars), offsets
