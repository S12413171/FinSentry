"""Deterministic customer-data format and checksum validators."""

import re
import unicodedata
from dataclasses import dataclass


AADHAAR_RE = re.compile(r"(?<!\d)\d{12}(?!\d)")
PAN_RE = re.compile(r"(?<![A-Z0-9])[A-Z]{5}\d{4}[A-Z](?![A-Z0-9])", re.I)
IFSC_RE = re.compile(r"(?<![A-Z0-9])[A-Z]{4}0[A-Z0-9]{6}(?![A-Z0-9])", re.I)
MOBILE_RE = re.compile(r"(?<!\d)(?:\+91[\s-]?)?[6-9]\d{9}(?!\d)")
EMAIL_RE = re.compile(r"(?<![\w.-])[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}(?![\w.-])", re.I)
NUMBER_RE = re.compile(r"(?<!\d)\d(?:[\d\s-]*\d)?(?!\d)")


@dataclass(frozen=True)
class Candidate:
    start: int
    end: int
    value: str
    kind: str


def luhn_valid(value: str) -> bool:
    normalized = unicodedata.normalize("NFKC", value)
    if not re.fullmatch(r"[0-9][0-9 -]*", normalized):
        return False
    digits = re.sub(r"[ -]", "", normalized)
    if not 13 <= len(digits) <= 19 or len(set(digits)) == 1:
        return False
    total = 0
    for index, digit in enumerate(reversed(digits)):
        number = int(digit)
        if index % 2 == 1:
            number *= 2
            if number > 9:
                number -= 9
        total += number
    return total % 10 == 0


def verhoeff_valid(value: str) -> bool:
    normalized = unicodedata.normalize("NFKC", value)
    if not re.fullmatch(r"[0-9][0-9 -]*", normalized):
        return False
    digits = re.sub(r"[ -]", "", normalized)
    if not digits:
        return False
    multiplication = (
        (0, 1, 2, 3, 4, 5, 6, 7, 8, 9),
        (1, 2, 3, 4, 0, 6, 7, 8, 9, 5),
        (2, 3, 4, 0, 1, 7, 8, 9, 5, 6),
        (3, 4, 0, 1, 2, 8, 9, 5, 6, 7),
        (4, 0, 1, 2, 3, 9, 5, 6, 7, 8),
        (5, 9, 8, 7, 6, 0, 4, 3, 2, 1),
        (6, 5, 9, 8, 7, 1, 0, 4, 3, 2),
        (7, 6, 5, 9, 8, 2, 1, 0, 4, 3),
        (8, 7, 6, 5, 9, 3, 2, 1, 0, 4),
        (9, 8, 7, 6, 5, 4, 3, 2, 1, 0),
    )
    permutation = (
        (0, 1, 2, 3, 4, 5, 6, 7, 8, 9),
        (1, 5, 7, 6, 2, 8, 3, 0, 9, 4),
        (5, 8, 0, 3, 7, 9, 6, 1, 4, 2),
        (8, 9, 1, 6, 0, 4, 3, 5, 2, 7),
        (9, 4, 5, 3, 1, 2, 6, 8, 7, 0),
        (4, 2, 8, 6, 5, 7, 3, 9, 0, 1),
        (2, 7, 9, 3, 8, 0, 6, 4, 1, 5),
        (7, 0, 4, 6, 9, 1, 3, 2, 5, 8),
    )
    inverse = (0, 4, 3, 2, 1, 5, 8, 7, 6, 9)
    checksum = 0
    for index, char in enumerate(reversed(digits)):
        checksum = multiplication[checksum][permutation[index % 8][int(char)]]
    return checksum == 0


def aadhaar_format(value: str) -> bool:
    normalized = unicodedata.normalize("NFKC", value)
    return bool(re.fullmatch(r"[2-9][0-9]{11}", normalized))


def aadhaar_checksum_valid(value: str) -> bool:
    normalized = unicodedata.normalize("NFKC", value)
    return aadhaar_format(normalized) and verhoeff_valid(normalized)


def pan_format(value: str) -> bool:
    return bool(PAN_RE.fullmatch(value))


def ifsc_format(value: str) -> bool:
    return bool(IFSC_RE.fullmatch(value))


def mobile_format(value: str) -> bool:
    digits = re.sub(r"\D", "", value)
    if digits.startswith("91") and len(digits) == 12:
        digits = digits[2:]
    return len(digits) == 10 and digits[0] in "6789"


def email_format(value: str) -> bool:
    return bool(EMAIL_RE.fullmatch(value))


def extract_candidates(text: str) -> list[Candidate]:
    candidates: list[Candidate] = []
    for regex, kind in (
        (EMAIL_RE, "EMAIL"),
        (IFSC_RE, "IFSC"),
        (PAN_RE, "PAN"),
        (AADHAAR_RE, "AADHAAR"),
        (MOBILE_RE, "INDIAN_MOBILE"),
    ):
        for match in regex.finditer(text):
            candidates.append(Candidate(match.start(), match.end(), match.group(), kind))
    return candidates
