"""Deterministic complaint redaction for persistent synthetic records."""
import re

PATTERNS=(
    # Payment cards and Aadhaar like numeric identifiers.
    (re.compile(r"(?<!\d)(?:\d[ -]?){12,19}(?!\d)"),"[REDACTED IDENTIFIER]"),
    (re.compile(r"(?<!\d)\d{8,11}(?!\d)"),"[REDACTED IDENTIFIER]"),
    (re.compile(r"(?i)\b[A-Z]{5}\d{4}[A-Z]\b"),"[REDACTED PAN]"),
    (re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b",re.I),"[REDACTED CONTACT]"),
    # Labeled account/CIF values, preserving surrounding complaint text.
    (re.compile(r"(?i)\b(?:account(?:\s+(?:number|no))?|acct|a/c|cif)(?:\s*(?:is|:|#|-))\s*[A-Z0-9-]{4,24}\b"),"account [REDACTED]"),
    (re.compile(r"(?i)\b(?:otp|pin|cvv|cvc|security code)(?:\s*(?:is|:|#|-))?\s*\d{3,8}\b"),"[REDACTED SECRET]"),
    (re.compile(r"(?i)\b(?:customer id|customer number|cif id)(?:\s*(?:is|:|#|-))\s*[A-Z0-9-]{4,24}\b"),"[REDACTED CUSTOMER ID]"),
)

def sanitize_complaint(description: str) -> str:
    result=description
    for pattern,replacement in PATTERNS: result=pattern.sub(replacement,result)
    # Reject instead of storing when likely credential material remains.
    if re.search(r"(?i)\b(?:otp|pin|cvv|cvc|security code)\b",result) and re.search(r"\d{3,8}",result):
        raise ValueError("UNSAFE_DESCRIPTION")
    return result.strip()
