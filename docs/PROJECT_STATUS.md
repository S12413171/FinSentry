# FinSentry project status

Updated: 2026-12-21

## Phase status

- Phase 1 foundation: complete and retained.
- Phase 2 deterministic guardrails: implementation and verification complete for the current acceptance scope. Semantic detection remains bounded and is documented below.
- Phase 3 local-first query resolution: not started.

## Repository state

- Branch `main`, baseline commit `1d7b58a`; no remote configured.
- Initial Phase 2 files were already uncommitted and were preserved.
- No destructive Git operation or remote push was performed.

## Phase 2 implementation

- Typed input/output contracts and direction-specific FastAPI endpoints.
- Reusable `enforce_output` entry point for knowledge, calculator, tool, LLM, and fallback response sources; it has no trusted bypass flag.
- Strict versioned policy bundle with required policy IDs, direction, enabled state, action, priority, severity, reason code, independent processing/LLM permissions, and required disclosures.
- Deterministic precedence: BLOCK > REQUIRE_AUTH > ESCALATE > MASK > ALLOW. Active policy obligations accumulate independently.
- Bounded Unicode normalization, span-based masking, context-aware PII and credential detection, card/Luhn validation, Aadhaar/Verhoeff validation, PAN/IFSC/mobile/email format checks, and configurable account/CIF patterns.
- Input advice, guarantee, injection, grievance, and authentication signals; direction-specific output advice and disclosure checks.
- Stable fail-closed decisions for policy, detection, normalization, and redaction errors. Public validation errors do not echo request values. Public endpoints omit policy traces.

## Verification

- `.venv\Scripts\python.exe -m compileall -q backend\src backend\tests`: passed.
- `.venv\Scripts\python.exe -m pytest backend\tests`: 139 passed.
- `.venv\Scripts\python.exe -m pip check`: no broken requirements.
- `npm run build` from `frontend/`: passed.
- `git diff --check`: passed.
- Repeatability tests confirm identical input/direction/policy/config produces equal decisions.
- ASGI tests assert input/output response semantics, safe output replacement, policy version, independent obligations, and safe validation errors.

## Limitations

- A checksum pass proves only mathematical consistency, not identity or ownership. Aadhaar is not looked up or authenticated.
- Account/CIF matching is configurable but cannot represent every institution's formats. Numeric context and unlabeled/obfuscated identifiers can still produce false positives or false negatives.
- Regex intent detection does not provide complete semantic protection against prompt injection, investment advice, quoted claims, or customer-data disclosure.
- Authentication, account ownership, financial tools, grievance persistence, local knowledge, calculators, and LLM orchestration are not yet implemented; later systems must invoke output enforcement server-side.
- No independent evaluation dataset, formal benchmark, regulatory certification, or production readiness claim is made.

## Next step

Phase 2 is ready for a checkpoint. Begin Phase 3 local-first resolution only after this checkpoint is reviewed; retain these guardrail contracts as the mandatory boundary for every future response producer.
