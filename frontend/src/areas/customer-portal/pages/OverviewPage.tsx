import { Icon } from "../../../components/Icon";
import type { OverviewProps } from "../portal-types";

function money(minor: number, currency: string) {
  return new Intl.NumberFormat("en-IN", { style: "currency", currency, minimumFractionDigits: 2 }).format(minor / 100);
}

function maskReference(reference: string) {
  return `•••• ${reference.slice(-4)}`;
}

function dateTime(value: string) {
  return new Intl.DateTimeFormat("en-IN", { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" }).format(new Date(value));
}

function greeting() {
  const hour = new Date().getHours();
  return hour < 12 ? "Good morning" : hour < 17 ? "Good afternoon" : "Good evening";
}

export default function OverviewPage({
  user, accounts, transactions, selectedAccount, loading, activityLoading, loadError,
  onRetry, onSelectAccount, onNavigate,
}: OverviewProps) {
  const total = accounts.reduce((sum, account) => sum + account.balance_minor, 0);
  const currency = accounts[0]?.currency ?? "INR";
  const selected = accounts.find((account) => account.account_id === selectedAccount);

  return <div className="page-stack overview-page">
    <header className="page-intro page-intro--overview">
      <div><span className="eyebrow">YOUR MONEY, IN PERSPECTIVE</span><h1>{greeting()}, {user.username}</h1><p>A clear view of the accounts connected to your demonstration session.</p></div>
      <button className="button button-outline" onClick={() => onNavigate("assistant")}><Icon name="spark" size={17} />Ask FinSentry</button>
    </header>

    <section className="balance-overview" aria-label="Available balances from your accounts">
      <div className="balance-overview__main">
        <div className="balance-overview__label"><span>AVAILABLE ACROSS YOUR ACCOUNTS</span><span className="demo-pill"><i /> DEMONSTRATION DATA</span></div>
        <div className="balance-overview__amount">{loading ? <span className="skeleton skeleton--amount" /> : money(total, currency)}</div>
        <div className="balance-overview__foot"><span>Combined available balance from {accounts.length} {accounts.length === 1 ? "account" : "accounts"}</span><span><Icon name="shield" size={15} />Protected customer session</span></div>
      </div>
      <div className="balance-overview__side"><span className="balance-overview__side-label">ACCOUNT SNAPSHOT</span><span className="balance-overview__account-count">{loading ? "—" : String(accounts.length).padStart(2, "0")}</span><span className="balance-overview__side-copy">{accounts.length === 1 ? "account available" : "accounts available"}</span><span className="balance-overview__side-line" /><span className="balance-overview__side-note">Balances are retrieved live from the local demo service.</span></div>
      <span className="balance-overview__seal" aria-hidden="true">F</span>
    </section>

    <section className="section-block accounts-block">
      <div className="section-head"><div><span className="eyebrow">CONNECTED ACCOUNTS</span><h2>Your accounts</h2></div><span className="section-count">{loading ? "Loading" : `${accounts.length} ${accounts.length === 1 ? "account" : "accounts"}`}</span></div>
      {loading ? <div className="account-table account-table--loading"><span /><span /><span /></div> : loadError ? <div className="inline-empty"><Icon name="info" size={20} /><strong>Account information is unavailable</strong><button className="text-link" onClick={onRetry}>Try again</button></div> : accounts.length === 0 ? <div className="inline-empty"><Icon name="wallet" size={20} /><strong>No accounts are linked to this customer session.</strong><span>Seed the local synthetic demo data, then refresh this page.</span><button className="text-link" onClick={onRetry}>Refresh account data</button></div> : <div className="account-table">
        {accounts.map((account, index) => <button className={`account-row${selectedAccount === account.account_id ? " is-selected" : ""}`} key={account.account_id} onClick={() => onSelectAccount(account.account_id)} aria-pressed={selectedAccount === account.account_id}>
          <span className="account-row__icon"><Icon name="bank" size={19} /></span>
          <span className="account-row__identity"><strong>Account</strong><small>DEMO ACCOUNT {String(index + 1).padStart(2, "0")} <i>·</i> {maskReference(account.account_id)}</small></span>
          <span className="account-row__amount"><strong>{money(account.balance_minor, account.currency)}</strong><small>Available balance</small></span>
          <span className="account-row__open"><Icon name="arrow-up-right" size={17} /></span>
        </button>)}
      </div>}
    </section>

    <section className="section-block action-block">
      <div className="section-head"><div><span className="eyebrow">HERE WHEN YOU NEED IT</span><h2>What would you like to do?</h2></div></div>
      <div className="action-grid">
        <button className="action-tile action-tile--assistant" onClick={() => onNavigate("assistant")}><span className="action-tile__icon"><Icon name="spark" size={20} /></span><span className="action-tile__copy"><strong>Ask FinSentry</strong><small>Banking questions and estimates</small></span><Icon name="arrow-up-right" size={18} /></button>
        <button className="action-tile" onClick={() => onNavigate("transfer")}><span className="action-tile__icon"><Icon name="transfer" size={20} /></span><span className="action-tile__copy"><strong>Prepare a transfer</strong><small>Review before you confirm</small></span><Icon name="arrow-up-right" size={18} /></button>
        <button className="action-tile" onClick={() => onNavigate("support")}><span className="action-tile__icon"><Icon name="support" size={20} /></span><span className="action-tile__copy"><strong>Get support</strong><small>Submit or follow a grievance</small></span><Icon name="arrow-up-right" size={18} /></button>
      </div>
    </section>

    <div className="overview-lower-grid">
      <section className="section-block activity-block">
        <div className="section-head"><div><span className="eyebrow">ACCOUNT ACTIVITY</span><h2>Recent transactions</h2></div>{accounts.length > 1 && <label className="account-filter"><span className="sr-only">Choose account</span><select value={selectedAccount} onChange={(event) => onSelectAccount(event.target.value)}>{accounts.map((account) => <option key={account.account_id} value={account.account_id}>{maskReference(account.account_id)}</option>)}</select><Icon name="chevron-down" size={15} /></label>}</div>
        {activityLoading ? <div className="transaction-loading"><span /><span /><span /></div> : !selected ? <div className="inline-empty"><Icon name="receipt" size={20} /><strong>Choose an account to see its activity.</strong></div> : transactions.length === 0 ? <div className="inline-empty"><Icon name="receipt" size={20} /><strong>No recent activity recorded.</strong><span>There are no transactions for {maskReference(selected.account_id)} in this demo.</span></div> : <div className="transaction-table">
          {transactions.map((transaction, index) => {
            const credit = transaction.type.toLowerCase().includes("credit");
            return <div className="transaction-item" key={`${transaction.reference}-${index}`}><span className={`transaction-item__icon${credit ? " is-credit" : ""}`}><Icon name={credit ? "arrow-down" : "arrow-up"} size={17} /></span><span className="transaction-item__details"><strong>{transaction.type.replaceAll("_", " ").toLowerCase()}</strong><small>{transaction.reference} · {dateTime(transaction.created_at)}</small></span><span className={`transaction-item__amount${credit ? " is-credit" : ""}`}>{credit ? "+" : "−"}{money(transaction.amount_minor, selected.currency)}</span></div>;
          })}
        </div>}
      </section>

      <aside className="principle-panel"><span className="principle-panel__icon"><Icon name="shield" size={20} /></span><span className="eyebrow">THE FINSENTRY APPROACH</span><h2>Clear steps.<br />Considered answers.</h2><p>Account data stays behind your customer session. Banking questions are screened, then resolved locally where supported.</p><div className="principle-panel__detail"><Icon name="lock" size={15} /><span>Transactions are prepared first and require a separate confirmation.</span></div><span className="principle-panel__wordmark">FINSENTRY <i>·</i> CUSTOMER DEMO</span></aside>
    </div>
  </div>;
}
