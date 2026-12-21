# FinSentry project instructions

## Scope and architecture
- FinSentry is deterministic guardrail middleware for BFSI conversational systems. Keep it independent of BankShield AI.
- Use the existing Python/FastAPI modular monolith, Pydantic contracts, SQLAlchemy/SQLite, and React/TypeScript/Vite app. Do not add services or infrastructure without a demonstrated need.
- Resolve requests locally first. An external LLM is optional, policy-gated, and never decides security, authorization, or transaction execution.
- Preserve existing work and inspect Git status before editing. Never reset, clean, discard user changes, or push without explicit authorization.

## Security
- Use synthetic customer data only. Keep secrets out of source and Git.
- Treat input and model output as untrusted. Enforce server-side authorization and deny by default.
- Fail closed when security policy or required validation is unavailable. Do not log raw PII, credentials, prompts, or exception payloads.
- Use bounded processing, strict typed contracts, deterministic policy versions, and safe validation errors.
- Never imply regulatory certification, production readiness, or unmeasured performance.

## Product and UI
- Keep customer and operator experiences separate; operator access requires backend authentication.
- Use forest green #123C35, warm ivory #F7F6F0, muted brass #B39A65, ink #252D2B, and sage #DCE8E2. Keep the restrained financial-services style and honest prototype labels.
- Do not implement later roadmap phases before the current phase is verified.

## Development workflow
- Inspect implementation and tests, make focused changes, run relevant backend tests, dependency checks, and frontend build, then update documentation and status with actual results.
- Do not claim a command or test ran unless it did. Use independent known checksum vectors and include false-positive, mixed-intent, failure, and repeatability tests.
- Keep policy configuration strict, versioned, direction-aware, and behavior-controlling. Keep independent obligations (masking, escalation, auth, processing permission, LLM permission, disclosures) visible in decisions.
- Record limitations and blockers clearly. Preserve existing project instructions in `.github/copilot-instructions.md`.
