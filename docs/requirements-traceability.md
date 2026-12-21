# Requirements Traceability Matrix

Scope: Phase 1 foundation, Phase 2 deterministic guardrail core, and Phase 3
local-first resolution. "Scaffolded" means structure or guidance exists; it
does not imply a complete capability.

| ID | Requirement | Evidence | Verification | Status |
| --- | --- | --- | --- | --- |
| FR-01 | Establish reusable deterministic BFSI guardrail middleware; chatbot is a demo client. | README, architecture | Documentation review | Implemented foundation |
| FR-02 | Document modular monolith and local-first resolution order. | Architecture and backend layout | Documentation review | Scaffolded |
| FR-03 | Establish bounded backend modules. | `backend/src/finsentry/` | Package review | Scaffolded |
| FR-04 | Create customer portal and protected console areas. | `frontend/src/areas/` | Production build | Scaffolded; no operator auth |
| FR-05 | Keep environment configuration free of committed secrets. | `.env.example`, config, `.gitignore` | Tests and Git review | Implemented |
| FR-06 | Provide minimal typed health endpoint. | `main.py`, health schema | Health tests | Implemented |
| FR-07 | Provide deterministic backend tests. | `backend/tests/` | Pytest | Implemented |
| FR-08 | Establish restrained forest/ivory/brass UI styling. | Frontend styles | Production build and source review | Scaffolded |
| FR-09 | Enforce direction-specific deterministic input and output policies. | Guardrail engine and API | Output and ASGI tests | Implemented with bounded semantics |
| FR-10 | Detect and mask/block sensitive identifiers and credentials. | Validators and detector | Synthetic format, checksum, and redaction tests | Implemented; not an identity check |
| FR-11 | Preserve independent obligations under mixed policy outcomes. | Contracts and engine | Mixed intent and policy conflict tests | Implemented |
| FR-12 | Fail closed on policy and evaluator failures without echoing input. | Engine and API validation handler | Failure tests and ASGI tests | Implemented |
| FR-13 | Distinguish financial education, personalized advice, and misleading market guarantees. | Input/output policy logic | Positive, negative, and quoted-claim tests | Implemented with known semantic limits |
| FR-14 | Distinguish account action/auth signals from complaints and general questions. | Routing signals in guardrail engine | Grievance/action regression tests | Implemented; no action execution |
| NFR-01 | Keep verdicts independent of LLMs and deny protected actions by default. | Engine and architecture | Deterministic tests | Implemented guardrail boundary; auth integration later |
| NFR-02 | Use versioned typed contracts and avoid raw sensitive data in public errors/traces. | Contracts, policies, API | Repeatability and safe error tests | Implemented for these endpoints |
| NFR-03 | Use synthetic data and keep secrets out of Git. | Fixtures and repo config | Git status review | Implemented |
| NFR-04 | Avoid unsupported regulatory and benchmark claims. | README and policy docs | Documentation review | Implemented |
| NFR-05 | Avoid unnecessary external infrastructure. | Project manifests | Local checks | Implemented |
| FR-15 | Retrieve structured, provenance-carrying banking knowledge and exclude stale entries. | `knowledge/entries.json`, `knowledge/repository.py` | Lookup, provenance, expiry, and category tests | Implemented; no live bank data feed |
| FR-16 | Classify local intents deterministically with stable confidence and tie breaks. | `routing/classifier.py` | Intent boundary and repeatability tests | Implemented; regex/token similarity has semantic limits |
| FR-17 | Extract financial amount, rate, tenure, and compounding entities without treating masked PII as amounts. | `calculators/financial.py` | Currency, lakh/crore, date, PII, and tenure tests | Implemented |
| FR-18 | Calculate illustrative FD, RD, and EMI values using Decimal and documented assumptions. | `calculators/financial.py`, calculator APIs | Independent mathematical examples and edge tests | Implemented; actual terms may differ |
| FR-19 | Clarify missing parameters with isolated expiring structured session state. | `routing/sessions.py`, `/api/v1/chat` | Multi-turn, cancellation, isolation, expiry tests | Implemented in-process only |
| FR-20 | Resolve locally before any optional external model path and report actual calls. | `routing/service.py`, metrics endpoint | Chat integration and zero-call tests | Implemented; Phase 3 makes zero external calls |
| FR-21 | Keep auth/action/grievance requests as safe workflow statuses until supported workflows exist. | Guardrail-integrated query service | Account, transfer, fraud, complaint ASGI tests | Implemented; no access/action/persistence occurs |

## Deferred after Phase 3

Authentication, account ownership, banking tools, grievance persistence, LLM
adapters, audit storage, durable analytics, formal evaluation dataset, and
production authorization remain later-phase work. Future response paths must
call the shared output enforcement contract server-side.
