# Phase 4 API contracts

All JSON examples use synthetic demonstration records. Protected routes use
`Authorization: Bearer <access_token>`. `account_id` is an opaque account
reference, not an internal database key. Monetary fields ending in `_minor`
are integer paise (INR minor units).

## Authentication and chat

`POST /api/v1/auth/login` accepts `{"username":"demo.customer","password":"..."}`
and returns `{"access_token":"<opaque>","token_type":"bearer","expires_in":1800,"role":"CUSTOMER"}`.
`POST /api/v1/auth/logout` requires a bearer token and returns
`{"status":"logged_out"}`. `GET /api/v1/auth/me` returns the server-derived
username and role.

`POST /api/v1/chat` accepts `{"text":"What is my account balance?"}` and
optional `session_id`. Without auth, this account inquiry returns typed chat
status `AUTH_REQUIRED`; with auth, a customer gets `routing_source` of
`AUTHORIZED_TOOL`. Authenticated recent-transaction requests use the same
route. Transfer language never confirms a transfer. Chat session IDs are
bound to the authenticated customer in this process.

## Accounts and transfers

`GET /api/v1/accounts` returns
`{"accounts":[{"account_id":"<opaque-ref>","balance_minor":2500000,"currency":"INR"}]}`.
`GET /api/v1/accounts/{account_id}/balance` returns the same list shape for
the selected owned account. `GET /api/v1/accounts/{account_id}/transactions`
returns at most 20 recent records with integer amount, type, reference, and
timestamp. Another customer's account and transactions return generic
`ACCOUNT_NOT_FOUND` (404).

`POST /api/v1/transfers/prepare` accepts
`{"source_account_id":"<owned-ref>","destination_account_id":"<synthetic-ref>","amount_minor":100000}`.
It returns a pending `transfer_id`, opaque account references, exact amount,
expiry, and `simulated:true`. It does not change balances.

`POST /api/v1/transfers/confirm` accepts
`{"transfer_id":"<pending-id>","confirmation":true,"idempotency_key":"unique-key-at-least-16-chars"}`.
Only a live owning customer session can confirm. Replays return a conflict;
no natural-language text can replace this operation. `SIMULATED_TRANSFER_COMPLETE`
means only the local synthetic SQLite transaction committed.

## Grievances and products

`POST /api/v1/grievances` requires auth and accepts account reference,
`category` (`SERVICE`, `TRANSACTION`, `FRAUD`, `OTHER`), and description. It
returns a `GR-...` reference only after commit. Customer `GET
/api/v1/grievances` lists only their records and `GET
/api/v1/grievances/{reference}` returns own status.

Compliance operators use `GET /api/v1/operator/grievances` with optional
`status` and `category`, then `GET
/api/v1/operator/grievances/{reference}` for sanitized text and status history.
`POST /api/v1/operator/grievances/{reference}/status` accepts a status from
`UNDER_REVIEW`, `ESCALATED`, or `RESOLVED`, subject to the transition table.
Operator access does not grant account or transfer privileges.

`GET /api/v1/products` is public demonstration catalogue metadata. Rate rows
include product, tenure range, category, rate, compounding frequency, effective
and review dates, source, and provenance (`DEMO_SYNTHETIC`). Expired products
are excluded from chat calculations.

`GET /api/v1/chat/metrics` requires a compliance operator bearer token and
includes `allowed_requests`, `masked_requests`, and
`guardrail_blocked_requests` alongside routing counters. Validation errors have
`SAFE_VALIDATION_ERROR`; auth uses `INVALID_CREDENTIALS` or `AUTH_REQUIRED`;
authorization failures use `ROLE_DENIED`; unknown owned resources use
non-enumerating not-found reason codes; provider and persistence failures
return safe service-unavailable responses. Public errors do not echo submitted
values.

## Phase 5.3 operator monitoring endpoints

All endpoints below require a `COMPLIANCE_OPERATOR` bearer token (`401` when
unauthenticated, `403 ROLE_DENIED` for customers).

- `GET /api/v1/operator/guardrail-events`: accepts optional `decision`
  (`ALLOW`, `MASK`, `BLOCK`, `ESCALATE`, `REQUIRE_AUTH`), `policy_id`
  (`^[A-Z0-9-]{1,40}$`), and `limit` (`1..200`). Returns metadata only
  (`request_id`, `direction`, `decision`, `policy_version`, `policy_ids`,
  `created_at`); never returns prompt text, credentials, tokens, or account IDs.
- `GET /api/v1/operator/audit-events`: accepts optional `limit` (`1..200`).
  Returns recent authentication events (`LOGIN_SUCCEEDED`, `LOGIN_FAILED`) and
  grievance status transitions (`GRIEVANCE_STATUS_CHANGED`) with actor category,
  without passwords, tokens, grievance descriptions, or account IDs.
- `GET /api/v1/operator/system-health`: returns the minimal liveness payload
  (`{"status":"ok","service":"finsentry"}`).
- `GET /api/v1/operator/grievances`: validates optional `status` and `category`
  query parameters (`422 SAFE_VALIDATION_ERROR` on invalid values).
- `GET /api/v1/operator/grievances/{reference}`: returns sanitized description
  and `status_history` attributed by role label (`SYSTEM`, `CUSTOMER`, or
  `COMPLIANCE_OPERATOR`) rather than personal usernames.
