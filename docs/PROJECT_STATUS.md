# FinSentry project status

Updated: 2026-12-22

## Phase status

- Phase 1 foundation: complete.
- Phase 2 deterministic guardrails: complete; prior 139-test checkpoint retained.
- Phase 3 local-first query resolution: implemented and verified.
- Phase 4: complete for the documented single-process synthetic prototype; verified below.
- Phase 5.1: reproducible deterministic evaluation implemented; measured misses are retained and documented.

## Phase 5.1 evaluation

- Dataset `finsentry-bfsi-2026-12-v1`: 57 hand-labeled synthetic cases across
  input guardrails (24), output guardrails (14), and routing intent (19).
- Input: verdict accuracy 23/24 (0.958); complete verdict-plus-policy-set
  matches 22/24; policy micro precision/recall/F1 1.000/0.909/0.952; exact
  policy-set accuracy 0.917.
- Output: verdict accuracy 14/14 (1.000); complete verdict-plus-policy-set
  matches 13/14; policy micro precision/recall/F1 1.000/0.952/0.976; exact
  policy-set accuracy 0.929.
- Routing intent accuracy: 18/19 (0.947). Identical metrics and failures were
  reproduced by two CLI runs with different timestamps.
- Measured misses: mixed PII plus credential cases omit `PII-001`; the input
  phrase “My transfer failed yesterday” does not activate `GRIEVE-001`; and
  “Calculate RD maturity ...” is classified as FD intent. No enforcement rules
  were changed to improve these scores.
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

- `.venv\Scripts\python.exe -m compileall -q backend\src backend\tests`: passed.
- `.venv\Scripts\python.exe -m pytest backend\tests`: 227 passed after Phase 5.1 evaluation tests.
- `.venv\Scripts\python.exe -m pip check`: no broken requirements.
- `npm run build` from `frontend/`: passed.
- `git diff --check`: passed.
- Phase 4 isolated tests cover customer/operator IDOR, session expiry/logout,
  authenticated chat tools, complaint redaction and status history, product
  freshness and local FD calculation, LLM fake/privacy/failure paths, file-backed
  concurrent transfer confirmation, idempotency, and injected rollback.

## Limitations and next phase

- Knowledge text is educational, not affiliated with a bank. RBI-linked system
  content is limited to cited source summaries; no institution rate or charge
  is claimed current. Freshness intervals require maintenance.
- Calculators are estimates: FD uses nominal periodic compounding; RD assumes
  end-of-month payments and an equivalent monthly rate; EMI assumes fixed-rate
  monthly amortization. Contract terms and lender schedules can differ.
- Sessions and metrics are process-local and reset on restart. Session IDs are
  bound to authenticated identity where chat state is used, but never serve as
  authentication credentials. All bank records and transfers are synthetic.
- Deterministic patterns can misclassify ambiguous language. Actual external
  LLM calls remain zero in automated tests; live configuration is unverified.
- Phase 5 may add customer and operator UI over the documented contracts; it
  must preserve guardrail and local-first routing.
