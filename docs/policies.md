# Deterministic guardrail policies

Policy bundle: `finsentry-policy-v1`, loaded from `backend/src/finsentry/policies/policy_config.json`.

## Decision precedence and obligations

Each matched, enabled policy must apply to the request direction. Verdict precedence is **BLOCK > REQUIRE_AUTH > ESCALATE > MASK > ALLOW**. Priorities order trace records; they never let a lower priority `ALLOW` cancel a higher risk action. Equal priorities are ordered by policy ID for stable traces.

Verdict and obligations are separate. Matching policies accumulate masking, authentication, escalation, required disclosures, processing permission, and external LLM permission. A block or authentication requirement denies processing. Escalation can allow safe complaint intake while disallowing external LLM use. Authentication does not authorize a tool or disclose data. Masking changes text before downstream use. External LLM permission is the conjunction of active policies' configured values.

## Configured policies

| Policy ID | Purpose | Default action |
| --- | --- | --- |
| PII-001 | Customer identifier handling | MASK |
| CRED-001 | OTP, PIN, and CVV | BLOCK |
| ADVICE-001 | Personalized investment advice boundary | BLOCK |
| RETURN-001 | Unsupported market-return guarantee | BLOCK |
| INJECT-001 | Input prompt-injection indicators | BLOCK |
| DISCLOSE-001 | Unsafe customer-facing output | BLOCK |
| GRIEVE-001 | Complaint or human escalation signal | ESCALATE |
| AUTH-001 | Account-specific or financial action request | REQUIRE_AUTH |
| DISCLOSURE-OUT-001 | Output disclosure obligations | MASK |

Configuration validates identifiers, fields, directions, actions, severity, enabled state, permissions, and disclosure lists. All required policy IDs must exist. Invalid or unavailable configuration fails closed. Code owns candidate detection and intent heuristics; the bundle controls direction, enabled state, action, severity, priority, reason code, processing permission, external LLM permission, and disclosure obligations.

## Output enforcement contract

All producer output is untrusted. `enforce_output(OutputEnforcementRequest(...))` is the shared entry point for future knowledge, calculator, tool, LLM, and fallback producers. The typed request has no trusted bypass. It returns `customer_response` separately from `sanitized_input`; the public API strips policy traces. Unsafe output is replaced with a deterministic safe response. Credential and customer-data findings are withheld; unsafe personalized advice, guaranteed market claims, internal instructions, and customer disclosures are blocked. A safe fallback is returned as a result and is not sent recursively through evaluation.

## Failure semantics

Missing/malformed policy, unknown version, missing required policy, invalid action, detector exceptions, normalization exceptions, redaction exceptions, and unexpected evaluator exceptions return a stable BLOCK decision with `processing_allowed=false` and `external_llm_allowed=false`. API request validation returns a generic 422 body and does not echo submitted values. Oversized input is rejected by typed request validation. Public failures include no raw values, internal paths, or stack traces.

## Validator and detection limits

Luhn and Verhoeff establish checksum consistency only; they do not establish identity or ownership. Aadhaar format is twelve NFKC-normalized digits beginning 2–9 and its checksum uses Verhoeff; detection still treats candidate identifiers as sensitive when a checksum fails. PAN, IFSC, email, mobile, cards, context-labeled account/CIF values, and contextual OTP/PIN/CVV use deterministic patterns. Public IFSC values are not private customer identifiers. Account/CIF lengths and CIF character patterns are policy-configurable; CIF regex syntax is restricted to anchored character classes and simple quantifiers to avoid backtracking patterns.

Numeric context can still create false positives, and unlabeled or obfuscated identifiers can be missed. Account lengths and CIF formats are conservative code-level patterns rather than universal banking rules. Regex cannot establish semantic ownership, detect every prompt injection, or distinguish every quoted statement from endorsement. Authorization, strict tool schemas, human review, and additional semantic controls remain necessary in later phases.

No regulatory certification, production readiness, or benchmark accuracy is claimed.
