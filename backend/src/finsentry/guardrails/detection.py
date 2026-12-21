"""Deterministic PII and security-indicator detection."""

from dataclasses import dataclass
import re

from finsentry.schemas.contracts import DetectionConfiguration
from finsentry.validators.customer_data import (
    aadhaar_format,
    aadhaar_checksum_valid,
    email_format,
    extract_candidates,
    ifsc_format,
    luhn_valid,
    mobile_format,
    pan_format,
)


@dataclass(frozen=True)
class Match:
    start: int
    end: int
    entity_type: str
    confidence: str


CARD_CONTEXT = re.compile(
    r"\b(card|debit card|credit card|cvv|card number|expiry)\b", re.I
)
ACCOUNT_CONTEXT = re.compile(
    r"\b(account|a/c|acct|bank account|savings account|current account|account number)\b",
    re.I,
)
CIF_CONTEXT = re.compile(r"\b(cif|customer id|customer identifier)\b", re.I)
OTP_CONTEXT = re.compile(r"\b(otp|one time password|one-time password)\b", re.I)
PIN_CONTEXT = re.compile(r"\b(pin|atm pin|debit pin|upi pin)\b", re.I)
CVV_CONTEXT = re.compile(r"\b(cvv|security code)\b", re.I)
REFERENCE_CONTEXT = re.compile(
    r"\b(?:order|transaction|tracking)\s+(?:id|identifier|number|reference)\b",
    re.I,
)


def map_span(
    text_offsets: list[int],
    start: int,
    end: int,
) -> tuple[int, int]:
    if not text_offsets:
        return 0, 0
    start_original = text_offsets[start]
    end_original = text_offsets[min(end - 1, len(text_offsets) - 1)] + 1
    return start_original, end_original


def overlap_resolve(matches: list[Match]) -> list[Match]:
    resolved: list[Match] = []
    for match in sorted(matches, key=lambda item: (item.start, -(item.end - item.start), item.entity_type)):
        if any(
            match.start < existing.end and existing.start < match.end
            for existing in resolved
        ):
            continue
        resolved.append(match)
    return sorted(resolved, key=lambda item: item.start)


def detect_entities(
    normalized_text: str,
    offsets: list[int],
    context: dict,
    configuration: DetectionConfiguration | None = None,
) -> tuple[list[Match], list[str]]:
    account_min = configuration.account_number_min_length if configuration else 6
    account_max = configuration.account_number_max_length if configuration else 18
    cif_min = configuration.cif_min_length if configuration else 5
    cif_max = configuration.cif_max_length if configuration else 12
    cif_pattern = re.compile(configuration.cif_pattern, re.I) if configuration else re.compile(r"^[A-Za-z0-9]+$")
    matches: list[Match] = []
    reason_codes: list[str] = []

    for candidate in extract_candidates(normalized_text):
        entity_type: str | None = None
        confidence = "MEDIUM"
        keep = False

        if candidate.kind == "EMAIL":
            keep = email_format(candidate.value)
            entity_type = "EMAIL"
        elif candidate.kind == "IFSC":
            keep = ifsc_format(candidate.value)
            entity_type = "IFSC"
            if keep:
                continue
        elif candidate.kind == "PAN":
            keep = pan_format(candidate.value)
            entity_type = "PAN"
        elif candidate.kind == "AADHAAR":
            keep = aadhaar_format(candidate.value)
            entity_type = "AADHAAR"
            confidence = "HIGH" if aadhaar_checksum_valid(candidate.value) else "MEDIUM"
        elif candidate.kind == "INDIAN_MOBILE":
            keep = mobile_format(candidate.value)
            entity_type = "INDIAN_MOBILE"

        if keep and entity_type:
            start, end = map_span(offsets, candidate.start, candidate.end)
            matches.append(Match(start, end, entity_type, confidence))

    for match in re.finditer(r"(?<!\d)\d(?:[\d -]*\d)?(?!\d)", normalized_text):
        raw = re.sub(r"[\s-]", "", match.group())
        start, end = map_span(offsets, match.start(), match.end())
        window = normalized_text[max(0, match.start() - 50):match.end() + 50]

        if 13 <= len(raw) <= 19:
            card_context = bool(CARD_CONTEXT.search(window))
            if card_context:
                matches.append(Match(
                    start,
                    end,
                    "CARD",
                    "HIGH" if luhn_valid(raw) else "MEDIUM",
                ))

        if re.search(r"^\d{12}$", raw):
            if aadhaar_format(raw):
                confidence = "HIGH" if aadhaar_checksum_valid(raw) else "MEDIUM"
                matches.append(Match(start, end, "AADHAAR", confidence))

        # Require a nearby account label; broad numeric scanning otherwise
        # mistakes amounts and transaction references for account identifiers.
        if ACCOUNT_CONTEXT.search(window) and not REFERENCE_CONTEXT.search(window) and account_min <= len(raw) <= account_max:
            matches.append(Match(
                start,
                end,
                "ACCOUNT",
                "HIGH" if not raw.isdigit() else "MEDIUM",
            ))
        if CIF_CONTEXT.search(window) and cif_min <= len(raw) <= cif_max and cif_pattern.fullmatch(raw):
            matches.append(Match(start, end, "CIF", "MEDIUM"))

    for label in CIF_CONTEXT.finditer(normalized_text):
        tail = normalized_text[label.end():min(len(normalized_text), label.end() + cif_max + 8)]
        candidate_match = re.match(r"\s*[:#-]?\s*([a-z0-9]+)", tail, re.I)
        if not candidate_match:
            continue
        value = candidate_match.group(1)
        if cif_min <= len(value) <= cif_max and cif_pattern.fullmatch(value):
            left = label.end() + candidate_match.start(1)
            right = label.end() + candidate_match.end(1)
            start, end = map_span(offsets, left, right)
            matches.append(Match(start, end, "CIF", "MEDIUM"))

    credential_patterns = (
        (OTP_CONTEXT, r"\b\d{4,8}\b", "OTP"),
        (PIN_CONTEXT, r"\b\d{4,6}\b", "PIN"),
        (CVV_CONTEXT, r"\b\d{3,4}\b", "CVV"),
    )
    for context_regex, number_regex, entity_type in credential_patterns:
        for label_match in context_regex.finditer(normalized_text):
            window = normalized_text[label_match.end():min(len(normalized_text), label_match.end() + 30)]
            for number_match in re.finditer(number_regex, window):
                absolute_start = label_match.start() + number_match.start()
                absolute_end = label_match.start() + number_match.end()
                start, end = map_span(offsets, absolute_start, absolute_end)
                matches.append(Match(start, end, entity_type, "HIGH"))

    resolved = overlap_resolve(matches)
    if resolved:
        for entity_type in sorted({match.entity_type for match in resolved}):
            if entity_type in {"OTP", "PIN", "CVV"}:
                reason_codes.append("CREDENTIAL_DETECTED")
            else:
                reason_codes.append("PII_DETECTED")
    return resolved, sorted(set(reason_codes))
