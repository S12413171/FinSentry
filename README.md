# FinSentry

FinSentry is a new project for deterministic guardrails and adaptive query
resolution in BFSI conversational systems. Its primary product is reusable
guardrail middleware; the banking chatbot is a demonstration client.

Phases 1–5.3 are implemented as a local demonstration. Phase 4 adds a local SQLite synthetic banking
prototype, server-side sessions, account ownership checks, simulated transfers,
grievance persistence, demonstration products, and an optional informational
LLM adapter. LLM processing is disabled by default. This is not a real bank
service or production payment processor; all demo data is synthetic.

The responsive customer portal (`/`) connects to the existing authenticated
account, transaction, chat, transfer, and grievance APIs. Transfers require a
separate explicit confirmation and are synthetic only. The separate compliance
operator console (`/operator`) requires a `COMPLIANCE_OPERATOR` session and
provides live routing metrics, metadata-only guardrail event monitoring,
grievance review and audited status transitions, audit history, and system
health checks. Both workspaces have been verified against the live backend in a
browser along with the backend test suite, dependency check, and frontend
production build. See [project status](docs/PROJECT_STATUS.md) and the
[customer portal smoke checklist](docs/customer-portal-smoke-test.md).

## Architecture and project plan

- [Architecture](docs/architecture.md)
- [Requirements traceability](docs/requirements-traceability.md)
- [Development plan](docs/development-plan.md)
- [Guardrail policies and failure semantics](docs/policies.md)
- [Phase 4 API contracts](docs/api-contracts.md)
- [BFSI evaluation protocol](docs/evaluation-protocol.md)
- [Phase 3 local-first resolution](docs/architecture.md#phase-3-local-first-resolution)
- [Permanent Copilot instructions](.github/copilot-instructions.md)

## Local development

Prerequisites: Python 3.11 or newer, Node.js 20 or newer, and npm.

1. Copy `.env.example` to `.env`. The example contains safe local-development
   defaults only; do not put secrets in tracked files.
2. Set up and run the backend:

   ```powershell
   py -3 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install --upgrade pip
   python -m pip install -e ".[dev]"
   python -m uvicorn finsentry.main:app --host 127.0.0.1 --port 8001 --reload
   ```

   The health endpoint is `http://127.0.0.1:8001/healthz` (matching the Vite
   development proxy in `frontend/vite.config.ts`).
3. In another terminal, run the frontend:

   ```powershell
   cd frontend
   npm install
   npm run dev
   ```

4. Initialize and seed synthetic demo data (safe to rerun):

   ```powershell
   python -m finsentry.seed_demo
   ```

   Local-only defaults are `demo.customer` / `DemoCustomer-2026!` and
   `demo.operator` / `DemoOperator-2026!`. Override with
   `FINSENTRY_DEMO_CUSTOMER_PASSWORD` and `FINSENTRY_DEMO_OPERATOR_PASSWORD`
   before the first seed. These are development credentials, never production
   secrets. The operator currently has no transaction execution privileges.

The default database is `./finsentry.db` and is ignored by Git. The session
signing secret is not needed: opaque random bearer tokens are held in memory
by hash and expire after `FINSENTRY_SESSION_TTL_SECONDS`; restart revokes all
sessions. Optional OpenAI-compatible settings are `FINSENTRY_LLM_PROVIDER`,
`FINSENTRY_LLM_MODEL`, `FINSENTRY_LLM_API_KEY`, and `FINSENTRY_LLM_BASE_URL`.
No credentials or paid call are required to start the app. Only general
informational fallback text can be sent to that provider.

## Checks

```powershell
python -m pytest
cd frontend
npm run build
```

Run the deterministic BFSI policy evaluation and write a JSON report outside
the repository:

```powershell
python -m finsentry.evaluation.runner --json-out "$env:TEMP\finsentry-evaluation.json"
```

The backend tests use synthetic inputs and do not call external services.
