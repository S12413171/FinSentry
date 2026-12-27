import { useState } from "react";
import type { FormEvent } from "react";
import { api } from "../../../api";
import type { Grievance } from "../../../api";
import { Icon } from "../../../components/Icon";
import type { PortalPageProps } from "../portal-types";

function masked(value: string) { return `•••• ${value.slice(-4)}`; }
function safeError(error: unknown) { return error instanceof Error ? error.message : "The support request could not be completed."; }

export default function SupportPage({ token, accounts, grievances, onRefresh }: PortalPageProps & { grievances: Grievance[] }) {
  const [pending, setPending] = useState(false);
  const [detailPending, setDetailPending] = useState(false);
  const [error, setError] = useState("");
  const [submitted, setSubmitted] = useState<Grievance | null>(null);
  const [selected, setSelected] = useState<Grievance | null>(null);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending) return;
    const form = event.currentTarget;
    const values = new FormData(form);
    setPending(true);
    setError("");
    setSubmitted(null);
    try {
      const result = await api.createGrievance(
        token,
        String(values.get("account") ?? ""),
        String(values.get("category") ?? "SERVICE"),
        String(values.get("description") ?? ""),
      );
      setSubmitted(result);
      form.reset();
      onRefresh();
    } catch (failure) {
      setError(safeError(failure));
    } finally {
      setPending(false);
    }
  }

  async function viewStatus(reference: string) {
    setDetailPending(true);
    setError("");
    try {
      setSelected(await api.grievance(token, reference));
    } catch (failure) {
      setError(safeError(failure));
    } finally {
      setDetailPending(false);
    }
  }

  return <div className="page-stack support-page">
    <header className="page-intro"><div><span className="eyebrow">CUSTOMER CARE</span><h1>Support, when you need it.</h1><p>Send a concern through the demonstration grievance workflow or check the status of a request you submitted.</p></div><span className="support-header-mark"><Icon name="support" size={21} /></span></header>

    <div className="support-layout">
      <section className="support-form-card">
        <div className="support-form-card__head"><span className="support-form-card__icon"><Icon name="message" size={20} /></span><div><span className="eyebrow">NEW REQUEST</span><h2>Tell us what happened</h2><p>Use a short, clear description. The backend sanitizes and validates it.</p></div></div>
        {accounts.length === 0 ? <div className="inline-empty"><Icon name="wallet" size={20} /><strong>A customer account is required.</strong><span>Refresh your account overview before submitting a grievance.</span><button className="text-link" onClick={onRefresh}>Refresh accounts</button></div> : <form className="banking-form" onSubmit={submit}>
          <label htmlFor="grievance-account">Related account</label>
          <div className="select-field"><Icon name="wallet" size={17} /><select id="grievance-account" name="account" defaultValue={accounts[0]?.account_id ?? ""} required>{accounts.map((account) => <option key={account.account_id} value={account.account_id}>{masked(account.account_id)}</option>)}</select><Icon name="chevron-down" size={16} /></div>
          <label htmlFor="grievance-category">Request type</label>
          <div className="select-field"><Icon name="receipt" size={17} /><select id="grievance-category" name="category" defaultValue="SERVICE"><option value="SERVICE">Service concern</option><option value="TRANSACTION">Transaction concern</option><option value="FRAUD">Fraud report · escalated</option><option value="OTHER">Other</option></select><Icon name="chevron-down" size={16} /></div>
          <label htmlFor="grievance-description">Description</label>
          <textarea className="banking-textarea" id="grievance-description" name="description" minLength={10} maxLength={1000} required rows={5} placeholder="Describe the concern in your own words…" />
          <div className="field-hint field-hint--split"><span>10–1,000 characters</span><span>Do not include passwords, PINs or OTPs.</span></div>
          {error && <div className="form-alert" role="alert"><Icon name="info" size={16} />{error}</div>}
          {submitted && <div className="submission-receipt" role="status"><span><Icon name="check" size={18} /></span><div><strong>Request submitted</strong><p>Backend reference: <b>{submitted.reference}</b> · {submitted.status}{submitted.escalated ? " · Escalated" : ""}</p></div></div>}
          <button className="button button-primary support-submit" type="submit" disabled={pending}>{pending ? <><span className="button-spinner" />Submitting request…</> : <>Submit grievance <Icon name="arrow-right" size={17} /></>}</button>
        </form>}
      </section>

      <aside className="support-history">
        <div className="support-history__head"><div><span className="eyebrow">YOUR REQUESTS</span><h2>Grievance history</h2></div><span className="history-count">{grievances.length}</span></div>
        {grievances.length === 0 ? <div className="history-empty"><span><Icon name="receipt" size={20} /></span><strong>No requests yet</strong><p>Requests submitted from your customer account will appear here.</p></div> : <div className="grievance-list">{grievances.map((item) => <button key={item.reference} type="button" className={`grievance-list__item${selected?.reference === item.reference ? " is-selected" : ""}`} onClick={() => void viewStatus(item.reference)}><span className="grievance-list__top"><span>{item.category ?? "CUSTOMER SUPPORT"}</span>{item.escalated && <i>ESCALATED</i>}</span><strong>{item.reference}</strong><span className="grievance-list__bottom"><span className={`status-dot status-dot--${item.status.toLowerCase()}`} />{item.status}<Icon name="arrow-up-right" size={15} /></span></button>)}</div>}
        {detailPending && <div className="status-loading"><span className="button-spinner" />Loading customer status…</div>}
        {selected && <div className="selected-grievance"><span className="eyebrow">BACKEND STATUS</span><div className="selected-grievance__value"><span className={`status-dot status-dot--${selected.status.toLowerCase()}`} /><strong>{selected.status}</strong></div><p>Reference {selected.reference}</p>{selected.escalated && <span className="status-callout"><Icon name="support" size={14} />Escalated for review</span>}</div>}
        {error && grievances.length > 0 && <div className="form-alert" role="alert"><Icon name="info" size={16} />{error}</div>}
      </aside>
    </div>
    <div className="support-guidance"><Icon name="shield" size={16} /><span>Customer endpoints only return grievances associated with your authenticated identity.</span></div>
  </div>;
}
