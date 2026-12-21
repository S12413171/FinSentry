# FinSentry

FinSentry is a new project for deterministic guardrails and adaptive query
resolution in BFSI conversational systems. Its primary product is reusable
guardrail middleware; the banking chatbot is a demonstration client.

Phase 1 foundation and Phase 2 deterministic input/output guardrail APIs are
implemented. The prototype UI is not a complete banking chatbot, and the
guardrails do not provide authentication, account ownership, persistent
grievance handling, or production compliance controls. All example data is
synthetic. See [policy behavior and limitations](docs/policies.md).

## Architecture and project plan

- [Architecture](docs/architecture.md)
- [Requirements traceability](docs/requirements-traceability.md)
- [Development plan](docs/development-plan.md)
- [Guardrail policies and failure semantics](docs/policies.md)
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
   python -m uvicorn finsentry.main:app --reload
   ```

   The health endpoint is `http://127.0.0.1:8000/healthz`.
3. In another terminal, run the frontend:

   ```powershell
   cd frontend
   npm install
   npm run dev
   ```

## Checks

```powershell
python -m pytest
cd frontend
npm run build
```

The backend tests use synthetic inputs and do not call external services.
