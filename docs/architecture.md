# FinSentry Architecture (Phases 1–3)

## Product boundary

FinSentry is reusable deterministic guardrail middleware for BFSI
conversational systems. The banking chatbot is a demonstration client, not the
product boundary. Phase 1 established the repository and health probe. Phase 2
adds deterministic input/output guardrail contracts and API endpoints. It does
not implement conversation handling, banking operations, authentication, or an
external model integration.

## Design principles

- **Deterministic security:** policy evaluation, validation, authorization,
  and security verdicts are ordinary application code and never delegated to
  an LLM.
- **Resolve locally first:** verified knowledge, deterministic calculators,
  clarification, and authorized tools are tried before an external LLM is
  considered. Policy must explicitly allow any later LLM use.
- **Fail closed:** missing identity, policy, authorization, or required
  validation means no protected action.
- **Traceable policy:** policy versions are explicit configuration and must
  accompany policy decisions and relevant audit evidence once those features
  exist. `foundation-v1` is a scaffold setting, not an implemented policy.
- **Minimize data:** use synthetic data for this phase; later logs and audit
  records must avoid raw sensitive content.

## Logical view

```mermaid
flowchart LR
    Client[Customer portal / demo client] --> API[FastAPI API boundary]
    API --> Guardrails[Deterministic guardrails]
    Guardrails --> Policies[Versioned policies]
    Guardrails --> Validators[Input and output validators]
    Guardrails --> Resolver[Adaptive query resolver]
    Resolver --> Knowledge[Verified local knowledge]
    Resolver --> Calculators[Deterministic calculators]
    Resolver --> Clarify[Clarification]
    Resolver --> Tools[Authorized tools]
    Resolver -. only when unresolved and policy permits .-> LLM[External LLM adapter]
    API --> Audit[Audit and analytics]
    API --> Storage[(SQLAlchemy / SQLite)]
    Console[Protected compliance console] --> API
```

The diagram describes intended boundaries, not completed features. The dotted
LLM path is optional and subordinate to local resolution and policy checks.

## Modular monolith

The backend is one deployable application with modules under `backend/src/
finsentry/`: `policies`, `validators`, `guardrails`, `routing`, `knowledge`,
`calculators`, `tools`, `authentication`, `llm_adapters`, `grievances`,
`audit`, `analytics`, and `evaluation`. Module boundaries are code ownership
and dependency boundaries, not independent services.

The React application is under `frontend/`. The Phase 5.2 customer portal is
the frontend entry point and uses the existing customer APIs. A compliance
operator console is a later phase. Client-side presentation is never a
substitute for server-side authentication and authorization.

## Phase 1 runtime

`GET /healthz` returns a typed, minimal liveness response. It does not expose
configuration, customer data, database state, or security verdicts. The
frontend began as a static prototype; Phase 5.2 provides a customer portal over
local synthetic banking APIs, with no real payment or operator functionality.

## Local development and data

SQLite is the default local database configuration. There is no Docker,
external infrastructure, or live service dependency in this phase. Do not
commit `.env`, databases, credentials, or real customer data. No regulatory
compliance or benchmark claim is made by this scaffold.

## Phase 2 guardrail boundary

`POST /api/v1/guardrails/input` evaluates customer input. `POST
/api/v1/guardrails/output` accepts an `OutputEnforcementRequest` and calls the
shared output enforcement component for future response sources. The output
request has no client trust flag. The response keeps sanitized input and
customer-facing response fields separate. Detailed policy traces are not
returned by public endpoints.

Actions resolve in deterministic order: BLOCK, REQUIRE_AUTH, ESCALATE, MASK,
ALLOW. All matched enabled policies still contribute independent obligations;
precedence selects a verdict and does not erase masking, authentication,
escalation, disclosures, processing permission, or external LLM restrictions.
See [policies](policies.md) for policy IDs, configuration behavior, failures,
and detection limitations.

Phase 2 does not provide identity verification, account ownership checks,
grievance persistence, tool execution, trusted tool output exemptions, or
semantic prompt-injection guarantees. Phase 3 adds a local resolver and
calculators but still does not authenticate users, execute account actions,
persist grievances, or call an external LLM.

## Phase 3 local-first resolution

`POST /api/v1/chat` applies input guardrails first, routes only sanitized text,
and passes every response through the Phase 2 output guardrail. The order is:
guardrail refusal or workflow status; deterministic calculation when required
entities are present; clarification when required entities are missing; fresh
local knowledge retrieval; permitted complex-question fallback eligibility;
then unresolved. No Phase 3 path invokes an LLM.

The JSON knowledge repository is `backend/src/finsentry/knowledge/entries.json`.
Entries carry stable IDs, intent/category, query patterns, answer, source title
and optional URL, effective date, last verification date, review interval,
institution scope, and personalization flag. Stale or future-dated entries are
not served. No current bank-specific rates or fees are populated. RBI NEFT,
RTGS, and grievance entries link to official RBI references; other entries are
product-independent educational text.

Intent rules are deterministic and tie-break by score then stable intent ID.
Knowledge phrase matches score 0.88 or 1.0; token similarity uses an
intersection-over-geometric-mean score scaled by 0.72. Retrieval has a 0.58
repository threshold and chat requires at least 0.65. Confidence labels are
HIGH (at least 0.80), MEDIUM (at least 0.65), and LOW (below 0.65). Low
confidence returns clarification or unresolved status.

FD, RD, and EMI endpoints are `POST /api/v1/calculators/fd`, `/rd`, and `/emi`.
FD uses `P(1 + r/m)^(m*t)` with quarterly compounding by default. RD treats
deposits as end-of-month instalments, converts the nominal rate to an
equivalent monthly rate, and applies the ordinary annuity future-value
formula. EMI uses fixed-rate monthly amortization; zero interest returns
principal divided by months. Decimal arithmetic is rounded half-up to cents.
Rates are user-supplied hypothetical inputs, not bank quotes. Actual terms may
differ.

Clarification state stores structured calculator fields in process memory for
15 minutes, keyed by a random session ID. `cancel`, `reset`, and `start over`
clear it. This is not authentication or durable session storage. Metrics are
in-process counters at `GET /api/v1/chat/metrics`; actual LLM calls remain zero
in Phase 3.

## Phase 4 local banking prototype

SQLAlchemy models persist synthetic users, profiles, accounts, transactions,
transfer preparations, grievances/history, products, and security events.
Money uses integer minor units and SQLite foreign keys are enabled. Run
`python -m finsentry.seed_demo` to create schema and add missing demo records.
Startup does not reset or seed the database.

Authentication uses scrypt password hashes and opaque bearer tokens. Only
SHA-256 token hashes are retained in an in-process map, with expiry and logout
revocation. Restart revokes sessions. Customer identity is derived from the
session; account and grievance routes filter by owner. Operator role alone
does not permit transaction execution.

The deterministic tool registry holds strict Pydantic inputs and typed outputs
for account summary/balance, recent transactions, transfer preparation and
confirmation, dispute registration, and grievance status. Dispatch checks the
server identity and required role before running handlers. Chat routes an
authenticated account query through this registry; private tool results are
never passed to the LLM adapter. Chat session IDs are separately owner-bound.

Transfer preparation stores an expiring pending record without changing
balances. Confirmation requires an explicit boolean, checks owner, expiry,
available funds and unique idempotency key, and debits/credits atomically with
SQLite `BEGIN IMMEDIATE`. No payment API is called.

Opaque `public_ref` values are returned to clients for selecting synthetic
accounts; internal database keys are not public identifiers. Confirmation
binds an idempotency key to owner, pending transfer, source, destination, and
amount. Conditional debit and a non-negative balance constraint protect
balances. Independent-session concurrency and injected post-debit rollback
tests exercise the atomic path.

LLM fallback is disabled by default. Configure `FINSENTRY_LLM_PROVIDER`,
`FINSENTRY_LLM_MODEL`, `FINSENTRY_LLM_API_KEY`, and `FINSENTRY_LLM_BASE_URL`
for an OpenAI-compatible provider. Only unresolved general informational
queries may reach it; output is screened by existing enforcement. Live
provider integration has not been tested. Production needs durable shared
sessions, migration management, and hardened deployment controls.
