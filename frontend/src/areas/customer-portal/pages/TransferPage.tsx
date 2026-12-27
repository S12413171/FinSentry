import { useRef, useState } from "react";
import type { FormEvent } from "react";
import { api } from "../../../api";
import type { TransferConfirmation, TransferPreparation } from "../../../api";
import { Icon } from "../../../components/Icon";
import type { PortalPageProps } from "../portal-types";

function money(minor: number, currency = "INR") {
  return new Intl.NumberFormat("en-IN", { style: "currency", currency, minimumFractionDigits: 2 }).format(minor / 100);
}
function masked(value: string) { return `•••• ${value.slice(-4)}`; }
function dateTime(value: string) { return new Intl.DateTimeFormat("en-IN", { dateStyle: "medium", timeStyle: "short" }).format(new Date(value)); }
function safeError(error: unknown) { return error instanceof Error ? error.message : "The transfer request could not be completed."; }

export default function TransferPage({ token, accounts, onRefresh }: PortalPageProps) {
  const [source, setSource] = useState("");
  const [destinationChoice, setDestinationChoice] = useState("");
  const [manualDestination, setManualDestination] = useState(false);
  const [preparation, setPreparation] = useState<TransferPreparation | null>(null);
  const [confirmation, setConfirmation] = useState<TransferConfirmation | null>(null);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const confirming = useRef(false);

  const sourceId = source || accounts[0]?.account_id || "";
  const sourceAccount = accounts.find((account) => account.account_id === sourceId);
  const destinations = accounts.filter((account) => account.account_id !== sourceId);

  async function prepare(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending) return;
    const values = new FormData(event.currentTarget);
    const destination = manualDestination
      ? String(values.get("destinationReference") ?? "").trim()
      : destinationChoice;
    const amount = Number(values.get("amount"));
    const amountMinor = Math.round(amount * 100);
    setError("");
    setNotice("");
    setConfirmation(null);
    if (!Number.isFinite(amount) || amount <= 0 || Math.abs(amount * 100 - amountMinor) > 0.00001) {
      setError("Enter an amount greater than zero with up to two decimal places.");
      return;
    }
    setPending(true);
    try {
      setPreparation(await api.prepareTransfer(token, sourceId, destination, amountMinor));
    } catch (failure) {
      setError(safeError(failure));
    } finally {
      setPending(false);
    }
  }

  async function confirm() {
    if (!preparation || confirming.current) return;
    confirming.current = true;
    setPending(true);
    setError("");
    try {
      const result = await api.confirmTransfer(token, preparation.transfer_id, crypto.randomUUID());
      setConfirmation(result);
      setPreparation(null);
      onRefresh();
    } catch (failure) {
      setError(safeError(failure));
    } finally {
      confirming.current = false;
      setPending(false);
    }
  }

  function discardReview() {
    setPreparation(null);
    setError("");
    setNotice("Review closed. The prepared transfer remains pending at the backend until its expiry; no funds were moved.");
  }

  return <div className="page-stack transfer-page">
    <header className="page-intro"><div><span className="eyebrow">MOVE MONEY, WITH INTENTION</span><h1>Transfers</h1><p>Prepare a synthetic transfer, check the details, then confirm it explicitly.</p></div><span className="simulated-chip"><Icon name="info" size={15} />Simulation only</span></header>

    <div className="transfer-layout">
      <section className="transfer-card">
        {!preparation && !confirmation && <>
          <div className="transfer-card__head"><div><span className="eyebrow">STEP 01 · DETAILS</span><h2>Set up a transfer</h2><p>Preparation checks the accounts and funds. It does not move money.</p></div><span className="transfer-step-icon"><Icon name="transfer" size={20} /></span></div>
          {accounts.length === 0 ? <div className="inline-empty"><Icon name="wallet" size={21} /><strong>No source accounts are available.</strong><span>Refresh your account overview before preparing a transfer.</span><button className="text-link" onClick={onRefresh}>Refresh accounts</button></div> : <form className="banking-form" onSubmit={prepare}>
            <label htmlFor="transfer-source">Source account</label>
            <div className="select-field"><Icon name="wallet" size={17} /><select id="transfer-source" name="source" required value={sourceId} onChange={(event) => { setSource(event.target.value); setDestinationChoice(""); setManualDestination(false); }}><option value="" disabled>Select an account</option>{accounts.map((account) => <option key={account.account_id} value={account.account_id}>{masked(account.account_id)} · {money(account.balance_minor, account.currency)} available</option>)}</select><Icon name="chevron-down" size={16} /></div>

            <label htmlFor="transfer-destination">Destination</label>
            <div className="select-field"><Icon name="bank" size={17} /><select id="transfer-destination" name="destination" required value={destinationChoice} onChange={(event) => { setDestinationChoice(event.target.value); setManualDestination(event.target.value === "manual"); }}><option value="" disabled>Select another account or enter a reference</option>{destinations.map((account) => <option key={account.account_id} value={account.account_id}>{masked(account.account_id)} · your other account</option>)}<option value="manual">Enter a supplied account reference</option></select><Icon name="chevron-down" size={16} /></div>
            <p className="field-hint">Choose another account you own or enter an opaque reference supplied for this demonstration.</p>
            {manualDestination && <><label htmlFor="transfer-reference">Supplied destination reference</label><input className="banking-input" id="transfer-reference" name="destinationReference" required minLength={1} maxLength={36} placeholder="Enter destination account reference" /></>}

            <label htmlFor="transfer-amount">Amount</label>
            <div className="money-input"><span>₹</span><input id="transfer-amount" name="amount" type="number" required min="0.01" max="100000" step="0.01" placeholder="0.00" /><small>INR</small></div>
            {sourceAccount && <div className="available-hint"><Icon name="info" size={15} /><span>Available from this source: <strong>{money(sourceAccount.balance_minor, sourceAccount.currency)}</strong></span></div>}
            {error && <div className="form-alert" role="alert"><Icon name="info" size={16} />{error}</div>}
            <button className="button button-primary transfer-submit" type="submit" disabled={pending}>{pending ? <><span className="button-spinner" />Preparing details…</> : <>Review transfer <Icon name="arrow-right" size={17} /></>}</button>
          </form>}
        </>}

        {preparation && <div className="transfer-review">
          <div className="transfer-card__head"><div><span className="eyebrow">STEP 02 · REVIEW</span><h2>Check the details carefully</h2><p>The backend has prepared this transfer. It is still pending and has not moved funds.</p></div><span className="transfer-step-icon"><Icon name="receipt" size={20} /></span></div>
          <div className="review-route"><span className="review-route__node"><Icon name="wallet" size={18} /></span><span className="review-route__line" /><span className="review-route__node review-route__node--destination"><Icon name="bank" size={18} /></span><div className="review-route__labels"><span>FROM <strong>{masked(preparation.source_account)}</strong></span><span>TO <strong>{masked(preparation.destination_account)}</strong></span></div></div>
          <div className="review-data"><div><span>Transfer amount</span><strong>{money(preparation.amount_minor)}</strong></div><div><span>Backend preparation</span><strong className="state-tag">{preparation.status}</strong></div><div><span>Preparation expires</span><strong>{dateTime(preparation.expires_at)}</strong></div></div>
          <div className="confirmation-warning"><Icon name="info" size={18} /><span>Confirm only if both accounts and the amount are correct. Confirmation asks the backend to complete the synthetic transfer.</span></div>
          {error && <div className="form-alert" role="alert"><Icon name="info" size={16} />{error}</div>}
          <div className="review-actions"><button className="button button-primary" onClick={() => void confirm()} disabled={pending}>{pending ? <><span className="button-spinner" />Confirming…</> : <>Confirm simulated transfer <Icon name="arrow-right" size={17} /></>}</button><button className="button button-secondary" onClick={discardReview} disabled={pending}>Close review</button></div>
          <p className="review-footnote">Closing this review does not cancel the backend preparation. It expires automatically; no funds move without confirmation.</p>
        </div>}

        {confirmation && <div className="transfer-confirmed"><span className="transfer-confirmed__seal"><Icon name="check" size={25} /></span><span className="eyebrow">STEP 03 · BACKEND CONFIRMATION</span><h2>Transfer confirmed</h2><p>The backend returned this result. This is a synthetic demonstration and no real payment rail was used.</p><div className="confirmed-amount">{money(confirmation.amount_minor)}</div><div className="confirmed-status"><span>Backend status</span><strong>{confirmation.status}</strong></div><div className="confirmed-status"><span>Simulation</span><strong>{confirmation.simulated ? "Yes · no real funds moved" : "No"}</strong></div><button className="button button-secondary" onClick={() => { setConfirmation(null); setNotice(""); }}>Prepare another transfer</button></div>}
        {notice && !preparation && !confirmation && <div className="transfer-notice" role="status"><Icon name="info" size={17} />{notice}</div>}
      </section>

      <aside className="transfer-aside">
        <div className="transfer-aside__steps"><span className="eyebrow">A DELIBERATE FLOW</span><h3>Review comes before action.</h3><div className="flow-step"><span>01</span><div><strong>Prepare</strong><p>Backend checks the source, destination and available funds.</p></div></div><div className="flow-step"><span>02</span><div><strong>Review</strong><p>See the exact amount and masked account references before acting.</p></div></div><div className="flow-step"><span>03</span><div><strong>Confirm</strong><p>Only your explicit confirmation sends the second request.</p></div></div></div>
        <div className="transfer-disclaimer"><Icon name="shield" size={18} /><div><strong>Demonstration only</strong><p>These accounts and transfers are synthetic. No payment network is connected.</p></div></div>
      </aside>
    </div>
  </div>;
}
