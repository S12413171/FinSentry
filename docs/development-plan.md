# Development Plan

Phases 1–4 are implemented in the current repository.
Future work remains unimplemented and must preserve the deterministic guardrail
boundary and local-first behavior.

## Phase 1 — Repository foundation (complete)

- Establish the modular monolith, environment configuration, architecture,
  traceability, health endpoint, and restrained prototype UI.

## Phase 2 — Deterministic guardrails (complete)

- Implement strict versioned policies, typed input/output contracts, PII and
  credential detection, masking, advice/guarantee boundaries, deterministic
  conflict precedence, safe APIs, and fail-closed behavior.

## Phase 3 — Local-first resolution (implemented and verified)

- Add freshness-aware structured banking knowledge and deterministic retrieval.
- Add Decimal-based FD, RD, and EMI calculators with explicit assumptions.
- Add deterministic intent/entity extraction, multi-turn clarification, and
  expiring in-memory session state.
- Enforce input/output guardrails around every chat response and return an
  LLM-fallback-eligible status without making any LLM calls.
- Add typed chat, category, calculator, and local metrics APIs.

## Phase 4 — Authentication and simulated tools (complete)

- Add synthetic accounts, authentication, ownership checks, and strictly
  simulated read/action tools. Provider-independent LLM integration is limited
  to policy-approved informational fallback. No real transactions execute.

## Phase 5 — Customer portal and protected console

- Connect customer flows and build the operator console over the protected
  Phase 4 grievance and metrics APIs.
- Phase 5.1 establishes a reproducible synthetic guardrail and intent
  evaluation before UI changes. See [the evaluation protocol](evaluation-protocol.md).

## Phase 6 — Audit and analytics

- Add persistent sanitized audit records, integrity checks, and durable metrics.

## Phase 7 — Evaluation and presentation

- Build a labeled held-out dataset, measure actual routing/detection behavior,
  document limitations, and prepare the demonstration and review materials.

## Phase 4 checkpoint

Phase 4 adds local synthetic persistence, server-derived customer authorization,
typed allowlisted tools, explicit simulated transfers, sanitized grievance
records and operator review, demonstration product calculations, and an opt-in
provider-independent informational fallback. See
[Phase 4 architecture](architecture.md#phase-4-local-banking-prototype) and
[Phase 4 traceability](requirements-traceability.md#phase-4-status). Remaining
limitations include process-local sessions, synthetic rates, and no live
provider verification. Phase 5 work must wait for review of this checkpoint.
