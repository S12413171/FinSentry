# Customer portal manual smoke test

This checklist uses the local synthetic demo database. It does not connect to
a real bank or payment rail.

## Start the application

From the repository root, in PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
python -m finsentry.seed_demo
python -m uvicorn finsentry.main:app --reload
```

In another terminal:

```powershell
cd frontend
npm run dev
```

Open the Vite URL, normally `http://localhost:5173`. The development proxy
forwards `/api` requests to `http://127.0.0.1:8000`.

The documented local customer credential is `demo.customer` /
`DemoCustomer-2026!`, unless the seed password was overridden before the
customer was first created.

The operator console is planned for Phase 5.3. Operator accounts must be
rejected by this customer portal. Operator credentials are not shown here.

## Authentication and overview

1. Submit an incorrect username or password; confirm the error is generic and
   the form does not echo the password. Toggle password visibility and confirm
   the sign-in button shows a loading state while a request is pending.
2. Sign in as the customer. Confirm the server-derived username appears and
   both returned synthetic accounts and balances render.
3. Select each account and confirm its own transactions or a clear empty state
   is shown. Account references should appear masked.
4. Reload while signed in; confirm the current session is checked through
   `/api/v1/auth/me`. Sign out and confirm the portal returns to sign-in.
5. Sign in with the documented operator account; confirm the customer portal
   rejects the non-customer role and does not show operator workflows.

## Assistant

1. Ask a general FAQ (for example, “How do NEFT transfers work?”) and confirm
   the returned backend answer and routing source appear.
2. Ask for an FD or RD estimate with amount, rate and tenure; confirm the
   answer includes the backend assumptions and rate provenance.
3. Ask for an account balance while signed in; confirm it uses an authorized
   tool response. Ask a question the backend cannot resolve and confirm the
   UI displays the backend clarification or unresolved response without
   inventing one.
4. Disconnect the backend and send a message; confirm a safe connection error
   appears with a retry action and the page remains usable after reconnecting.
5. Confirm the assistant starts with a prompt-discovery workspace and its
   suggested questions are grouped by account, deposits, loans/EMI, payments,
   and complaints/support. Clicking one should submit that exact question.
6. Test “What are the current FD rates?” and confirm any returned synthetic
   catalogue rate is labeled as demonstration data, not a bank quote. Test
   “Calculate EMI for a loan of INR 500000” without rate/tenure and confirm a
   backend clarification is displayed.
7. Submit “My transfer failed yesterday.” and “How do I raise a complaint?”;
   confirm the response and any escalation/clarification status come from chat.

## Simulated transfer

1. Select one owned account as the source and the other owned account as the
   destination. Enter an amount within the displayed available balance.
2. Prepare the transfer; confirm the review screen shows the backend amount,
   masked source and destination references, pending status, and expiry.
3. Close the review and confirm no success state appears. The prepared backend
   transfer remains pending until it expires; closing the review does not
   cancel a server-side preparation.
4. Prepare again and explicitly confirm. Confirm the UI only displays success
   after the backend returns `SIMULATED_TRANSFER_COMPLETE` and labels it as a
   simulation. Refresh the overview and inspect updated backend balances.
5. Try an amount above the available balance; confirm the backend error is
   shown and no confirmation is possible.

## Grievances and responsive layout

1. Submit a service grievance tied to an owned account with a safe description.
   Confirm the backend reference and status are shown.
2. Confirm the returned grievance appears under support history and its detail
   is fetched from the customer grievance endpoint.
3. Submit a fraud category and confirm the backend-provided escalated status
   is displayed.
4. Try unsafe credential text and confirm the backend validation message is
   shown without echoing the submitted description.
5. Repeat the overview, chat, transfer review, and support checks at a narrow
   mobile viewport. Confirm navigation remains usable and content does not
   overflow horizontally.
