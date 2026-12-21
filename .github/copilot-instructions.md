# FinSentry Copilot Instructions

These constraints are permanent project guidance. Apply them to every change.

## Architecture

- Keep the product a Python/FastAPI modular monolith with typed Pydantic API
  contracts, SQLAlchemy persistence, and a React/TypeScript/Vite frontend.
- Keep policies, validators, guardrails, routing, knowledge, calculators,
  tools, authentication, LLM adapters, grievances, audit, analytics, and
  evaluation in their own backend modules. Preserve clear boundaries; avoid
  premature microservices and infrastructure dependencies.
- Resolve a request in this order: verified local knowledge, deterministic
  calculators, clarification, and authorized tools. Consider an external LLM
  only after those paths cannot resolve it and policy allows it.
- Security verdicts and authorization must be deterministic and must never
  depend on an LLM. Authorization is deny-by-default; security failures fail
  closed.
- Keep policy versions explicit and include them in policy decisions and
  relevant audit evidence when those features are implemented.

## Security and data handling

- Use synthetic data in examples, fixtures, demos, and tests. Never add real
  customer or account data, credentials, API keys, or other secrets.
- Never commit secrets. Read local configuration from environment variables;
  commit only safe placeholders in `.env.example`.
- Do not log request bodies, raw prompts, credentials, account identifiers, or
  other raw sensitive data. Prefer minimized, structured, redacted metadata.
- Validate and authorize every protected operation on the server. Do not treat
  frontend visibility or route guards as authorization.
- Fail closed on missing policy, identity, authorization, or validation state.
  Surface operational errors explicitly without returning success-shaped
  fallbacks.
- Do not claim regulatory compliance or invent performance, accuracy, or
  benchmark results.

## Testing and quality

- Add focused deterministic Pytest tests for backend behavior and use typed
  contracts at API boundaries.
- Test security decisions independently of any LLM or network service.
- Run relevant tests, lint/type checks, and builds; report commands and actual
  results. Never claim a check ran if it did not.
- Use synthetic fixtures and avoid nondeterministic clocks, network calls, or
  hidden environmental assumptions in tests.
- Keep changes surgical and update directly related documentation.

## UI

- Use an ivory base, forest-green primary color, and muted brass accents.
- Favor calm, legible financial-services layouts with clear hierarchy and
  restrained use of panels.
- Do not use generic dark cybersecurity dashboards, neon gradients, or
  excessive cards.
- Label prototype/demo content honestly. Do not imply that incomplete
  authentication, authorization, data, or controls are production-ready.
- Keep customer-portal and protected-compliance-console experiences separate.
  The compliance console must be protected by backend authorization when
  implemented; a client-side check is never sufficient.
