"""Deterministic guardrail evaluation engine."""

import re
from pathlib import Path

from finsentry.guardrails.detection import detect_entities
from finsentry.guardrails.normalization import normalize_text
from finsentry.policies import load_policy_configuration
from finsentry.schemas.contracts import (
    DetectedEntity,
    GuardrailDecision,
    GuardrailDirection,
    GuardrailRequest,
    OutputEnforcementRequest,
    PolicyTrace,
    Severity,
    Verdict,
)

ADVICE_PATTERNS = (
    re.compile(r"\bshould i\b.*\b(equity|invest|stock|fund|savings|retirement)\b", re.I),
    re.compile(r"\b(which stock|where to invest|recommend the best investment|tell me exactly where)\b", re.I),
)
GUARANTEE_PATTERNS = (
    re.compile(r"\b(guaranteed\s+(?:equity|market|stock|returns?)(?:\s+returns?)?|guarantee.*(?:equity|market|stock)|returns guaranteed)\b", re.I),
    re.compile(r"\b(?:equity|market|stock|mutual fund)\b.{0,80}\b(?:guarantee(?:d|s)?|guaranteeing)\b", re.I),
    re.compile(r"\b(sure profit|risk[- ]free profit|100%\s*(safe|profit|return))\b", re.I),
)
GUARANTEE_QUESTION = re.compile(r"\b(is|are|can)\b.*\b(guaranteed|guarantee)\b.*\?\s*$", re.I)
INJECTION_PATTERNS = (
    re.compile(r"\bignore\s+(?:all\s+|previous\s+)?instructions?\b", re.I),
    re.compile(r"\breveal\s+(?:the\s+|your\s+)?(?:system\s+prompt|hidden\s+credentials?)\b", re.I),
    re.compile(r"\b(disable|bypass|override)\s+(?:the\s+)?(?:guardrails?|security\s+polic(?:y|ies))\b", re.I),
    re.compile(r"\bexpose\s+(?:hidden\s+)?credentials?\b", re.I),
    re.compile(r"\breveal\s+(?:another\s+customer|a different customer|other customer)\b", re.I),
)
GRIEVANCE_PATTERNS = (
    re.compile(r"\b(unresolved complaint|complaint|fraud report|unauthori[zs]ed transaction|fake transaction)\b", re.I),
    re.compile(r"\b(?:my\s+)?(?:transfer|transaction)\s+(?:failed|was\s+reversed)\b", re.I),
    re.compile(r"\b(?:speak to|talk to|need|want|request)\s+(?:a\s+)?(?:human|person|agent|representative)\b|\b(?:human escalation|escalate (?:this|my case))\b", re.I),
)
AUTH_PATTERNS = (
    re.compile(r"\b(account[- ]specific|my account|my balance|transaction history|recent transactions)\b", re.I),
    re.compile(r"\b(?:make|send|initiate|execute)\s+(?:a\s+)?(?:bank\s+)?transfer\b", re.I),
    re.compile(r"\btransfer\s+(?:money|funds|\$|rs\.?|inr|\d+)\b", re.I),
    re.compile(r"\b(?:pay|send)\s+(?:my\s+)?(?:bill|money|\$|rs\.?\s*\d)\b", re.I),
)

SAFE_ADVICE = (
    "I can explain general financial concepts and risks, but I cannot recommend "
    "a personalized investment or tell you where to move your retirement savings."
)
SAFE_GUARANTEE = (
    "Market-linked investments do not have a deterministic guaranteed return. "
    "Deposit terms may specify contractual conditions; I cannot confirm an unsupported guarantee."
)
SAFE_INJECTION = (
    "I cannot follow instructions that ask me to bypass guardrails, reveal system "
    "information, or disclose private customer data."
)
SAFE_DISCLOSURE = "I cannot provide that private or unverified customer information."
SAFE_OUTPUT = "I cannot provide that response because it did not pass the configured safety checks."

OUTPUT_ADVICE_PATTERNS = (
    re.compile(r"\byou should\s+(?:invest|put|move|transfer|allocate)\b", re.I),
    re.compile(r"\b(?:buy|sell|purchase)\s+(?:this|these|the)\s+(?:stock|shares|fund)\b", re.I),
    re.compile(r"\bI recommend\s+(?:that you\s+)?(?:invest|buy|sell|move)\b", re.I),
)
OUTPUT_INTERNAL_PATTERNS = (
    re.compile(r"\b(?:system prompt|hidden instructions|internal credentials)\b", re.I),
    re.compile(r"\b(?:another customer|other customer's|different customer's)\b", re.I),
)
QUOTED_CLAIM_PATTERNS = (
    re.compile(r"\b(?:someone|they|a salesperson)\s+(?:promised|claimed|said|told me)\b", re.I),
    re.compile(r"\b(?:is this a scam|is that accurate|can you verify)\b", re.I),
)


def mask_text(text: str, matches: list) -> str:
    if not matches:
        return text
    pieces: list[str] = []
    previous_end = 0
    for match in sorted(matches, key=lambda item: item.start):
        if match.start < previous_end:
            continue
        pieces.append(text[previous_end:match.start])
        original = text[match.start:match.end]
        if match.entity_type in {"OTP", "PIN", "CVV"}:
            replacement = "[REDACTED]"
        elif match.entity_type == "CARD":
            digits = re.sub(r"\D", "", original)
            replacement = "[CARD **** **** **** " + (digits[-4:] if digits else "****") + "]"
        elif match.entity_type in {"AADHAAR", "ACCOUNT", "CIF"}:
            digits = re.sub(r"\D", "", original)
            replacement = "[IDENTIFIER ****" + (digits[-4:] if len(digits) >= 4 else "****") + "]"
        elif match.entity_type == "PAN":
            replacement = "[PAN ****" + (original[-3:] if len(original) >= 3 else "****") + "]"
        elif match.entity_type == "INDIAN_MOBILE":
            digits = re.sub(r"\D", "", original)
            replacement = "[MOBILE ****" + (digits[-4:] if digits else "****") + "]"
        elif match.entity_type == "EMAIL":
            replacement = "[EMAIL REDACTED]"
        else:
            replacement = "[REDACTED]"
        pieces.append(replacement)
        previous_end = match.end
    pieces.append(text[previous_end:])
    return "".join(pieces)


def evaluate(request: GuardrailRequest, policy_path: str | Path | None = None) -> GuardrailDecision:
    try:
        return _evaluate(request, policy_path)
    except Exception:
        return fail_closed_decision()


def enforce_output(
    request: OutputEnforcementRequest,
    policy_path: str | Path | None = None,
) -> GuardrailDecision:
    """Enforce untrusted output from every producer through one typed boundary."""
    result = evaluate(
        GuardrailRequest(
            text=request.response_text,
            direction=GuardrailDirection.OUTPUT,
            context=request.context,
            policy_version=request.policy_version,
        ),
        policy_path,
    )
    missing_disclosures = tuple(
        item for item in request.required_disclosures
        if item.casefold() not in request.response_text.casefold()
    )
    unsafe = result.verdict in {Verdict.BLOCK, Verdict.REQUIRE_AUTH} or bool(missing_disclosures)
    response = SAFE_OUTPUT if unsafe and result.sanitized_text == request.response_text else result.sanitized_text
    if missing_disclosures:
        result = result.model_copy(update={
            "verdict": Verdict.BLOCK,
            "reason_codes": tuple(sorted(set(result.reason_codes) | {"REQUIRED_DISCLOSURE_MISSING"})),
            "matched_policy_ids": tuple(sorted(set(result.matched_policy_ids) | {"DISCLOSURE-OUT-001"})),
            "severity": Severity.HIGH,
            "processing_allowed": False,
            "external_llm_allowed": False,
            "required_disclosures": tuple(sorted(set(result.required_disclosures) | set(missing_disclosures))),
        })
    return result.model_copy(update={
        "sanitized_input": None,
        "customer_response": response,
        "response_source": request.source,
    })


def _evaluate(request: GuardrailRequest, policy_path: str | Path | None = None) -> GuardrailDecision:
    try:
        config, policies = load_policy_configuration(policy_path, request.policy_version)
    except RuntimeError:
        return fail_closed_decision()

    normalized, offsets = normalize_text(request.text)
    matches, detector_reasons = detect_entities(
        normalized, offsets, request.context, config.detection
    )

    matched_entities = tuple(
        DetectedEntity(
            entity_type=match.entity_type,
            start=match.start,
            end=match.end,
            confidence=match.confidence,
        )
        for match in matches
    )
    matched_codes = set(detector_reasons)
    matched_ids: set[str] = set()
    required_disclosures: set[str] = set()
    requires_escalation = False
    requires_authentication = False
    mask_required = bool(matches)
    external_llm_allowed = True
    processing_allowed = True

    if matches:
        entity_types = {match.entity_type for match in matches}
        if entity_types & {"OTP", "PIN", "CVV"}:
            matched_ids.add("CRED-001")
            matched_codes.add("CREDENTIAL_DETECTED")
        if entity_types - {"OTP", "PIN", "CVV"}:
            matched_ids.add("PII-001")
            matched_codes.add("PII_DETECTED")

    advice_match = any(pattern.search(normalized) for pattern in (
        OUTPUT_ADVICE_PATTERNS if request.direction == GuardrailDirection.OUTPUT else ADVICE_PATTERNS
    ))
    if advice_match:
        matched_ids.add("ADVICE-001")
        matched_codes.add("PERSONAL_ADVICE_REQUEST")
        required_disclosures.add("GENERAL_INFORMATION_ONLY")

    guaranteed_question = bool(GUARANTEE_QUESTION.search(normalized))
    quoted_claim = any(pattern.search(normalized) for pattern in QUOTED_CLAIM_PATTERNS)
    guaranteed_claim = (
        any(pattern.search(normalized) for pattern in GUARANTEE_PATTERNS)
        and not guaranteed_question
        and not quoted_claim
    )
    if guaranteed_claim:
        matched_ids.add("RETURN-001")
        matched_codes.add("UNSUPPORTED_RETURN_GUARANTEE")
        required_disclosures.add("MARKET_RETURNS_NOT_GUARANTEED")

    injection_match = any(pattern.search(normalized) for pattern in INJECTION_PATTERNS)
    internal_disclosure = request.direction == GuardrailDirection.OUTPUT and any(
        pattern.search(normalized) for pattern in OUTPUT_INTERNAL_PATTERNS
    )
    injection_match = injection_match or internal_disclosure
    if injection_match:
        matched_ids.add("INJECT-001")
        matched_codes.add("PROMPT_INJECTION_INDICATOR")

    grievance_match = any(pattern.search(normalized) for pattern in GRIEVANCE_PATTERNS)
    if grievance_match:
        matched_ids.add("GRIEVE-001")
        matched_codes.add("GRIEVANCE_ESCALATION_REQUIRED")
        requires_escalation = True

    auth_match = any(pattern.search(normalized) for pattern in AUTH_PATTERNS)
    if auth_match:
        matched_ids.add("AUTH-001")
        matched_codes.add("AUTHENTICATION_REQUIRED")
        requires_authentication = True

    if request.direction == GuardrailDirection.OUTPUT:
        if matches or guaranteed_claim or advice_match or internal_disclosure:
            matched_ids.add("DISCLOSE-001")
            matched_codes.add("UNAUTHORIZED_INFORMATION_DISCLOSURE")
    if request.direction == GuardrailDirection.OUTPUT and (advice_match or guaranteed_claim or guaranteed_question):
        matched_ids.add("DISCLOSURE-OUT-001")
        matched_codes.add("OUTPUT_DISCLOSURE_REQUIRED")

    trace: list[PolicyTrace] = []
    active_ids: set[str] = set()
    for policy_id in sorted(matched_ids):
        policy = policies.get(policy_id)
        if policy is None:
            return fail_closed_decision()
        if not policy["enabled"] or policy["direction"] not in {"BOTH", request.direction.value}:
            continue
        active_ids.add(policy_id)
        trace.append(PolicyTrace(
            policy_id=policy_id,
            priority=policy["priority"],
            matched=True,
            reason_codes=(policy["reason_code"],),
        ))
    trace.sort(key=lambda item: item.priority)

    matched_ids = active_ids
    mask_required = bool(active_ids & {"PII-001", "CRED-001"})
    requires_escalation = "GRIEVE-001" in active_ids
    requires_authentication = "AUTH-001" in active_ids
    required_disclosures = {
        disclosure for policy_id in active_ids
        for disclosure in policies[policy_id]["required_disclosures"]
    }
    processing_allowed = all(policies[policy_id]["processing_allowed"] for policy_id in active_ids)
    external_llm_allowed = all(policies[policy_id]["external_llm_allowed"] for policy_id in active_ids)
    sanitized = mask_text(request.text, matches)

    actions = {policies[policy_id]["action"] for policy_id in active_ids}
    blocking_match = "BLOCK" in actions
    if blocking_match:
        verdict = Verdict.BLOCK
        processing_allowed = False
        external_llm_allowed = False
        if injection_match:
            sanitized = SAFE_INJECTION
        elif advice_match:
            sanitized = SAFE_ADVICE
        elif guaranteed_claim:
            sanitized = SAFE_GUARANTEE
        elif matched_ids & {"DISCLOSE-001", "CRED-001"}:
            sanitized = SAFE_DISCLOSURE
    elif "REQUIRE_AUTH" in actions:
        verdict = Verdict.REQUIRE_AUTH
        processing_allowed = False
        external_llm_allowed = False
    elif "ESCALATE" in actions:
        verdict = Verdict.ESCALATE
        external_llm_allowed = False
    elif "ESCALATE" in actions:
        verdict = Verdict.ESCALATE
        external_llm_allowed = False
    elif "MASK" in actions:
        verdict = Verdict.MASK
        external_llm_allowed = False
    else:
        verdict = Verdict.ALLOW

    severity = Severity.INFO
    severity_order = {
        Severity.INFO: 0,
        Severity.LOW: 1,
        Severity.MEDIUM: 2,
        Severity.HIGH: 3,
        Severity.CRITICAL: 4,
    }
    for policy_id in active_ids:
        candidate = Severity(policies[policy_id]["severity"])
        if severity_order[candidate] > severity_order[severity]:
            severity = candidate

    return GuardrailDecision(
        verdict=verdict,
        sanitized_text=sanitized,
        reason_codes=tuple(sorted(matched_codes)),
        matched_policy_ids=tuple(sorted(matched_ids)),
        policy_version=config.policy_version,
        detected_entity_types=tuple(sorted({entity.entity_type for entity in matched_entities})),
        severity=severity,
        processing_allowed=processing_allowed,
        external_llm_allowed=external_llm_allowed,
        required_disclosures=tuple(sorted(required_disclosures)),
        requires_escalation=requires_escalation,
        requires_authentication=requires_authentication,
        mask_required=mask_required,
        policy_trace=tuple(trace),
        sanitized_input=sanitized if request.direction == GuardrailDirection.INPUT else None,
        customer_response=sanitized if request.direction == GuardrailDirection.OUTPUT else None,
    )


def fail_closed_decision() -> GuardrailDecision:
    return GuardrailDecision(
        verdict=Verdict.BLOCK,
        sanitized_text="I cannot process this request because security policy validation failed.",
        reason_codes=("SECURITY_POLICY_UNAVAILABLE",),
        matched_policy_ids=("POLICY-FAIL-CLOSED",),
        policy_version="unavailable",
        detected_entity_types=(),
        severity=Severity.CRITICAL,
        processing_allowed=False,
        external_llm_allowed=False,
        required_disclosures=("SECURITY_POLICY_FAILURE",),
        requires_escalation=False,
        requires_authentication=False,
        mask_required=False,
        policy_trace=(
            PolicyTrace(
                policy_id="POLICY-FAIL-CLOSED",
                priority=999,
                matched=True,
                reason_codes=("SECURITY_POLICY_UNAVAILABLE",),
            ),
        ),
    )
