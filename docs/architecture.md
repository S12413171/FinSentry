# FinSentry Architecture (Phase 1)

## Product boundary

FinSentry is reusable deterministic guardrail middleware for BFSI
conversational systems. The banking chatbot is a demonstration client, not the
product boundary. This phase establishes the repository shape and a health
probe; it does not implement conversation handling, banking operations, policy
decisions, authentication, or an external model integration.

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

The React application is under `frontend/`. Its `customer-portal` and
`protected-compliance-console` areas are distinct UI entry points/scaffolds.
Client-side presentation is never a substitute for server-side authentication
and authorization.

## Phase 1 runtime

`GET /healthz` returns a typed, minimal liveness response. It does not expose
configuration, customer data, database state, or security verdicts. The
frontend is a static prototype with no live banking or compliance functionality.

## Local development and data

SQLite is the default local database configuration. There is no Docker,
external infrastructure, or live service dependency in this phase. Do not
commit `.env`, databases, credentials, or real customer data. No regulatory
compliance or benchmark claim is made by this scaffold.
