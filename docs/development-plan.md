# Development Plan

This plan is phased. Phase 1 and Phase 2 are implemented in the current repository. Later phases remain unimplemented.

## Phase 1 â€” Repository foundation (complete)

- Establish architecture, scope, requirements traceability, development plan,
  local environment configuration, and permanent Copilot constraints.
- Scaffold the FastAPI/Pydantic/SQLAlchemy backend and requested bounded
  modules.
- Add a typed liveness endpoint and deterministic smoke test.
- Scaffold a React/TypeScript/Vite/Tailwind UI with the requested visual
  direction and separate customer/compliance areas.
- Verify backend tests and frontend production build.

**Exit criteria:** fresh local setup is documented; backend health smoke test
passes; frontend production build passes; no secrets or real customer data are
added; phase boundary is documented.

## Phase 2 — Policy and deterministic guardrail core (implemented and verified)

- Define strict versioned policy configuration and deterministic evaluation.
- Enforce input and output policies with independent obligations and deterministic conflict precedence.
- Add sensitive data validation, redaction, advice and guarantee boundaries, and fail-closed API behavior.
- Verify policy boundaries, mixed intents, invalid configuration, output source enforcement, and API semantics with the backend suite.

## Phase 3 â€” Local-first query resolution (not started)

- Add verified-knowledge retrieval, deterministic calculators, clarification
  contracts, and explicitly authorized tool interfaces.
- Establish typed routing outcomes and audit-safe metadata.
- Demonstrate that local resolution precedes any optional model adapter.

## Phase 4 â€” Demo client and protected console (not started)

- Build customer-facing demo flows and a separately protected compliance
  console.
- Enforce authentication and authorization on the backend, not just in the UI.
- Populate demonstrations exclusively with synthetic data.

## Phase 5 â€” Grievances, audit, analytics, and evaluation (not started)

- Define safe grievance workflows, minimized audit evidence, aggregate
  analytics, and reproducible evaluation fixtures.
- Publish measured results only when backed by reproducible runs; do not imply
  regulatory compliance without appropriate independent evidence and review.
