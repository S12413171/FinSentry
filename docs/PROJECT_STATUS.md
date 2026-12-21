# FinSentry project status

Updated: 2026-12-21

## Phase status

- Phase 1 foundation: complete.
- Phase 2 deterministic guardrails: complete; prior 139-test checkpoint retained.
- Phase 3 local-first query resolution: implemented and verified.
- Phase 4 authentication, simulated tools, and provider integration: not started.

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
- `.venv\Scripts\python.exe -m pytest backend\tests`: 200 passed.
- `.venv\Scripts\python.exe -m pip check`: no broken requirements.
- `npm run build` from `frontend/`: passed.
- `git diff --check`: passed.
- ASGI tests cover knowledge, FD/RD/EMI APIs, multi-turn clarification, auth and
  escalation workflow statuses, output guardrails, safe validation, metrics,
  and zero actual LLM calls.

## Limitations and next phase

- Knowledge text is educational, not affiliated with a bank. RBI-linked system
  content is limited to cited source summaries; no institution rate or charge
  is claimed current. Freshness intervals require maintenance.
- Calculators are estimates: FD uses nominal periodic compounding; RD assumes
  end-of-month payments and an equivalent monthly rate; EMI assumes fixed-rate
  monthly amortization. Contract terms and lender schedules can differ.
- Sessions and metrics are process-local and reset on restart. Session IDs are
  not authentication. No account data is accessed, no transfer is executed,
  and no grievance is persisted.
- Deterministic patterns can misclassify ambiguous language. Complex fallback
  is eligibility metadata only; actual LLM calls remain zero.
- Phase 4 can add synthetic identity/authentication and simulated banking
  tools, but must preserve guardrail and local-first routing.
