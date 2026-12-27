# FinSentry project status

Updated: 2026-12-27

## Phase status

- Phase 1 foundation: complete.
- Phase 2 deterministic guardrails: complete; prior 139-test checkpoint retained.
- Phase 3 local-first query resolution: implemented and verified.
- Phase 4: complete for the documented single-process synthetic prototype; verified below.
- Phase 5.1: reproducible deterministic evaluation complete; all 57 cases passed at the pushed checkpoint.
- Phase 5.2: premium customer portal implemented and browser-verified against
  existing backend APIs.
- Phase 5.3: compliance operator console (`/operator`) complete for the local
  single-process synthetic prototype; backend tests, dependency check,
  frontend production build, and live browser verification pass.

## Phase 5.1 evaluation

- Dataset `finsentry-bfsi-2026-12-v1`: 57 hand-labeled synthetic cases across
  input guardrails (24), output guardrails (14), and routing intent (19).
- Input guardrails: 24/24 cases passed.
- Output guardrails: 14/14 cases passed.
- Routing intent: 19/19 cases passed.
- Two evaluation runs produced identical metrics and failures at the pushed
  Phase 5.1 checkpoint.
- See [evaluation protocol](evaluation-protocol.md) for scoring, hashes,
  reproduction and dataset limitations.

## Phase 4 implementation

- SQLAlchemy SQLite schema includes users, profiles, integer-minor-unit
  accounts, transactions, pending transfers, grievances/history, products, and
  security events. `python -m finsentry.seed_demo` safely seeds synthetic
  records. Startup creates missing tables and does not reset data.
- Passwords use scrypt. Opaque bearer tokens are held as hashes in process
  memory, expire, and are revoked at logout/restart. Login errors are generic.
- Customer routes derive identity from the session and enforce ownership.
  Opaque public account references prevent internal account keys from serving
  as frontend IDs. Operator role does not grant transaction execution.
- A strict typed registry dispatches account summary, balance, transactions,
  transfer preparation/confirmation, dispute registration, and grievance status
  after role and session checks. Authenticated chat supports local account
  summary and recent transactions; transfer chat cannot execute an action.
- Transfers prepare without changing balances and confirm with explicit
  boolean, expiry, ownership and funds revalidation, unique idempotency key,
  and atomic SQLite transaction. Results are labeled simulated.
- Grievances persist sanitized descriptions and status; fraud reports are
  escalated. Compliance operators can filter and inspect sanitized details,
  and make audited status transitions. Fresh synthetic product rates feed FD
  calculations.
- Disabled, fake, and OpenAI-compatible adapters exist. Real provider use is
  opt-in and output is checked by the existing deterministic policy.

Phase 4 scope is complete for a local single-process prototype. Sessions are
process-local and restart-revoked; no migration framework or distributed
revocation is provided. Product rates are demonstration data, not live quotes.
This is not production banking/payment processing.

## Phase 5.2 customer portal

- Replaced the frontend scaffold with a customer-only responsive portal. It
  uses `POST /api/v1/auth/login`, `GET /api/v1/auth/me`, and
  `POST /api/v1/auth/logout`; the opaque bearer token is held in
  `sessionStorage` until server-provided expiry and cleared on expiry or
  authenticated 401 responses. Operator accounts are rejected from this UI.
- Account balances and recent transactions use authenticated customer routes.
  Account references are masked; balances and activity are rendered only from
  backend responses.
- The assistant opens on a full prompt-discovery workspace with account,
  deposit, loan/EMI, payment, and complaint/support categories. Suggested
  questions submit to `POST /api/v1/chat`; the returned conversation session
  ID is preserved across portal navigation, with user-facing routing/workflow
  metadata. Shift+Enter supports multiline questions and failed requests can
  be retried.
- The login screen explains customer access, shows the default seeded customer
  demo credential with an override caveat, provides password visibility and
  pending states, and identifies compliance access as a Phase 5.3 console.
- Transfer preparation and explicit confirmation use the existing transfer
  endpoints. The UI reports the backend response and labels it simulated.
- Grievance creation, customer-owned lists, and status detail use existing
  customer grievance routes. No operator console is part of this phase.
- No profile endpoint or recipient directory exists. The username from
  `/auth/me` is used for the greeting; transfer destinations can be selected
  from the customer’s own listed accounts or entered as a supplied opaque
  reference for backend validation.
- Frontend production build passed; the complete backend suite passed 233
  tests (including Phase 5.3 authorization, ownership, filter validation,
  session-expiry, and audit-hygiene tests) and `pip check` reported no broken
  requirements.
- Live browser verification completed across both `/` (customer portal) and
  `/operator` (compliance console); see Phase 5.3 below.

## Phase 5.3 compliance operator console

- Added dedicated operator sign-in and restricted workspace at `/operator`
  backed by `COMPLIANCE_OPERATOR` server-side role checks and a separate
  `sessionStorage` key from the customer portal.
- Added metadata-only `guardrail_events` persistence for chat input
  enforcement (`request_id`, `direction`, `decision`, `policy_version`,
  bounded `policy_ids`, timestamp) with no prompts, credentials, bearer tokens,
  or account identifiers.
- Extended routing metrics with `allowed_requests`, `masked_requests`, and
  `guardrail_blocked_requests`.
- Added operator-only endpoints: `GET /api/v1/operator/guardrail-events`
  (filterable by `decision`, `policy_id`, `limit`),
  `GET /api/v1/operator/audit-events` (authentication events and grievance
  status transitions without passwords, tokens, descriptions, or account IDs),
  and `GET /api/v1/operator/system-health`.
- Hardened `GET /api/v1/operator/grievances` query-parameter validation and
  replaced username exposure in `GET /api/v1/operator/grievances/{id}` status
  history with role labels (`SYSTEM`, `CUSTOMER`, `COMPLIANCE_OPERATOR`).
- Fixed operator console filter isolation so Guardrail monitoring filters do
  not overwrite Overview's recent activity feed, fixed mobile sign-out access
  in the operator topbar, added workspace-neutral `ROLE_DENIED` and operator
  reason-code error messages, fixed the operator session-checking label, and
  fixed `.login-principles` stacked label display at tablet/mobile widths.
- Live browser verification passed across all 16 checks on desktop (`1280x800`)
  and mobile (`390x844`) with zero console errors: customer and operator role
  rejection, customer Overview/Assistant (6 live chat requests covering ALLOW,
  REQUIRE_AUTH, MASK, BLOCK, ESCALATE, and FD calculator)/scroll/preservation/
  simulated transfer prepare-close-confirm/grievance submission, operator
  Overview/Guardrail filtering/Grievance review & audited `UNDER_REVIEW`
  transition/Audit history filtering/System health/mobile sign-out.
- Also verified chatbot failure handling when stopping the backend (`POST
  /api/v1/chat -> HTTP 500`, safe alert + `Retry` button, no duplicate user
  bubble) and post-restart session expiry (`Retry -> HTTP 401`, session cleared
  with sign-in notice). Mocked request-abort/artificial-delay interception is
  not supported by the built-in browser tool, so sub-100ms in-flight spinner
  capture remains unverified in browser automation.

## Phase 3 implementation

- Structured JSON knowledge entries cover FD, RD, savings/current accounts,
  interest and loans, EMI, foreclosure/prepayment, cards, KYC, PAN/Aadhaar
  handling, IFSC, NEFT/RTGS/IMPS/UPI, disputes, fraud, grievances, account
  security, investment risk, rates, charges, and transfer education.
- Every entry has stable ID, intent/category, patterns, answer, source title,
  optional URL, effective date, last verification date, review interval,
  institution scope, and personalization flag. Stale/future-dated entries are
  excluded. There is no live bank rate or fee feed.
- Deterministic intent and entity extraction route local FAQs, FD/RD/EMI
  calculations, rate/charge uncertainty, account workflows, complaints, fraud,
  and human escalation. Knowledge retrieval uses fixed confidence thresholds.
- Clarification state stores structured calculator entities in process memory
  for 15 minutes. Sessions are separate; cancellation clears state.
- FD/RD/EMI use Decimal arithmetic and pass output text through Phase 2 output
  enforcement. Chat input is screened first and all customer responses are
  screened before return.
- In-process counters separate local answers from clarification, auth,
  escalation, block, unresolved, and fallback-eligible outcomes. No LLM call is
  performed in Phase 3.

## Verification

- `.\.venv\Scripts\python.exe -m pytest -q`: 233 passed (with 2 FastAPI
  `on_event` deprecation warnings).
- `.\.venv\Scripts\python.exe -m pip check`: no broken requirements found.
- `npm --prefix frontend run build`: passed (`tsc -b && vite build`).
- `git diff --check`: passed (LF/CRLF line-ending notices only).
- Live browser verification: passed across `/` (customer portal) and `/operator`
  (compliance operator console) on desktop (`1280x800`) and mobile (`390x844`)
  with zero console errors.
- Phase 4/5.3 isolated tests cover customer/operator IDOR, customer cannot
  access operator endpoints, operator cannot bypass customer ownership or
  execute transfers/customer chats, invalid filter parameter rejection (422),
  session expiry/logout, authenticated chat tools, complaint redaction and
  role-only status history, guardrail metadata-only recording without prompt
  or token leakage, product freshness and local FD/RD calculation, LLM
  fake/privacy/failure paths, file-backed concurrent transfer confirmation,
  idempotency, and injected rollback.

## Limitations and remaining caveats

- Knowledge text is educational, not affiliated with a bank. RBI-linked system
  content is limited to cited source summaries; no institution rate or charge
  is claimed current. Freshness intervals require maintenance.
- Calculators are estimates: FD uses nominal periodic compounding; RD assumes
  end-of-month payments and an equivalent monthly rate; EMI assumes fixed-rate
  monthly amortization. Contract terms and lender schedules can differ.
- Sessions and chat metrics are process-local and reset on restart. Session IDs
  are bound to authenticated identity where chat state is used, but never serve
  as authentication credentials. All bank records and transfers are synthetic.
- Deterministic patterns can misclassify ambiguous language. Actual external
  LLM calls remain zero in automated tests; live configuration is unverified.
- Vite dev proxy targets `http://127.0.0.1:8001`; start uvicorn with `--port
  8001` for local development.
- FastAPI `@app.on_event("startup")` emits a deprecation warning (lifespan
  handler recommended in a future cleanup).
- Built-in browser automation does not support request aborting/delaying, so
  the transient in-flight chat loading indicator and mocked `NETWORK_ERROR`
  retry recovery were not captured under artificial latency.
