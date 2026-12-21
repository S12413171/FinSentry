# Development Plan

Phase 1, Phase 2, and Phase 3 are implemented in the current repository.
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

## Phase 4 — Authentication and simulated tools (next)

- Add synthetic accounts, authentication, ownership checks, and strictly
  simulated read/action tools. Add provider-independent LLM integration only
  behind policy approval and safe timeouts. Never execute real transactions.

## Phase 5 — Customer portal and protected console

- Connect customer flows and build backend-protected operator functionality.

## Phase 6 — Audit and analytics

- Add persistent sanitized audit records, integrity checks, and durable metrics.

## Phase 7 — Evaluation and presentation

- Build a labeled held-out dataset, measure actual routing/detection behavior,
  document limitations, and prepare the demonstration and review materials.
