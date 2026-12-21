# Requirements Traceability Matrix

Scope: Phase 1 foundation only. “Scaffolded” means the structure or guidance
exists; it does not imply the complete capability is implemented.

| ID | Requirement | Phase 1 evidence | Verification | Status |
|---|---|---|---|---|
| FR-01 | Establish a fresh FinSentry repository foundation for reusable deterministic BFSI guardrails; chatbot is a demo client. | `README.md`, `docs/architecture.md` | Documentation review | Scaffolded |
| FR-02 | Document modular-monolith boundaries and local-first resolution order. | `docs/architecture.md`, `backend/src/finsentry/` | Documentation and package-layout review | Scaffolded |
| FR-03 | Create separate modules for policies, validators, guardrails, routing, knowledge, calculators, tools, authentication, LLM adapters, grievances, audit, analytics, and evaluation. | `backend/src/finsentry/` | Import/package discovery | Scaffolded |
| FR-04 | Create customer-portal and protected-compliance-console frontend areas. | `frontend/src/areas/` | Frontend production build | Scaffolded |
| FR-05 | Add environment configuration with no committed secrets. | `.env.example`, `.gitignore`, `backend/src/finsentry/config.py` | `backend/tests/test_config.py` and Git status review | Implemented (baseline) |
| FR-06 | Provide a typed health endpoint. | `backend/src/finsentry/main.py`, `backend/src/finsentry/schemas/health.py` | `backend/tests/test_health.py` | Implemented (baseline) |
| FR-07 | Add backend smoke tests. | `backend/tests/test_health.py` | `python -m pytest` | Implemented (baseline) |
| FR-08 | Establish ivory, forest-green, muted-brass prototype styling without dark/neon/excessive-card patterns. | `frontend/src/styles.css`, `frontend/src/App.tsx` | Frontend production build and visual source review | Scaffolded |
| NFR-01 | Security decisions remain deterministic and independent of LLMs; authorization defaults to deny and security controls fail closed. | `.github/copilot-instructions.md`, `docs/architecture.md` | Future policy/authorization tests required | Guidance only |
| NFR-02 | Use explicit policy versions, typed API contracts, deterministic tests, and no raw sensitive-data logging. | `.github/copilot-instructions.md`, `.env.example`, typed health schema/test | Health smoke test; feature-level tests deferred | Partial foundation |
| NFR-03 | Keep all data synthetic; never commit secrets. | `.env.example`, `.gitignore`, `.github/copilot-instructions.md` | Git status review | Scaffolded |
| NFR-04 | Make no unsupported regulatory compliance or benchmark claims. | `README.md`, `docs/architecture.md`, `.github/copilot-instructions.md` | Documentation review | Scaffolded |
| NFR-05 | No Docker or external infrastructure dependency for local development. | `README.md`, project manifests | Local install/test/build | Implemented (baseline) |

## Deferred beyond Phase 1

Guardrail policies and enforcement, query resolution, knowledge ingestion,
calculators, authorized tools, authentication, LLM adapters, grievances,
audit events, analytics, evaluation, persistence models, and production
authorization are not implemented in this phase.
