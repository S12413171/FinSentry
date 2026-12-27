import type { FormEvent } from "react";
import { Icon } from "../../components/Icon";

export default function OperatorLoginScreen({ onSubmit, pending, error, notice }: {
  onSubmit: (event: FormEvent<HTMLFormElement>) => void;
  pending: boolean;
  error: string;
  notice: string;
}) {
  return <main className="login-page login-page--signature operator-login-page">
    <section className="login-story">
      <a className="brand-lockup brand-lockup--light" href="/operator" aria-label="FinSentry compliance operations">
        <span className="brand-lockup__monogram">F</span>
        <span><strong>FinSentry</strong><small>Compliance operations</small></span>
      </a>
      <div className="login-story__message">
        <span className="eyebrow eyebrow--light">CONTROLLED OPERATOR ACCESS</span>
        <h1>Decisions with<br /><em>a clear trail.</em></h1>
        <p>Review live guardrail activity, operational routing metrics, and audited grievance status changes from one restricted workspace.</p>
        <div className="login-story__rule"><span /> Role checked by the backend <i>·</i> Readable audit trail</div>
      </div>
      <div className="login-principles" aria-label="Operator console controls">
        <div><span className="principle-icon"><Icon name="shield" size={17} /></span><strong>Restricted</strong><small>Operator role required</small></div>
        <div><span className="principle-icon"><Icon name="lock" size={17} /></span><strong>Audited</strong><small>Case changes recorded</small></div>
        <div><span className="principle-icon"><Icon name="grid" size={17} /></span><strong>Read only</strong><small>No payment controls</small></div>
      </div>
      <div className="login-story__foot"><span>COMPLIANCE OPERATIONS</span><span>LOCAL DEMONSTRATION</span></div>
    </section>
    <section className="login-side" id="operator-signin">
      <div className="login-side__top"><span className="eyebrow">OPERATOR ACCESS</span><span className="local-status"><i /> Protected session</span></div>
      <div className="login-panel">
        <div className="login-panel__heading">
          <span className="login-panel__icon"><Icon name="shield" size={22} /></span>
          <div><span className="eyebrow">COMPLIANCE WORKSPACE</span><h2>Sign in securely.</h2></div>
        </div>
        <p className="login-panel__intro">Use your compliance operator account. Customer accounts cannot enter this workspace.</p>
        {notice && <div className="notice-banner" role="status"><Icon name="info" size={17} />{notice}</div>}
        <form className="login-form" onSubmit={onSubmit}>
          <label htmlFor="operator-username">Operator username</label>
          <div className="field-with-icon"><Icon name="message" size={17} /><input id="operator-username" name="username" autoComplete="username" required maxLength={80} /></div>
          <label htmlFor="operator-password">Password</label>
          <div className="field-with-icon"><Icon name="lock" size={17} /><input id="operator-password" name="password" type="password" autoComplete="current-password" required maxLength={256} /></div>
          {error && <div className="form-alert" role="alert"><Icon name="info" size={16} />{error}</div>}
          <button className="button button-primary login-submit" type="submit" disabled={pending}>
            {pending ? <><span className="button-spinner" />Checking operator role…</> : <>Open compliance workspace <Icon name="arrow-right" size={18} /></>}
          </button>
        </form>
        <div className="operator-note"><span className="operator-note__icon"><Icon name="lock" size={18} /></span><div><strong>Access is verified server side</strong><span>Every operator API request checks the authenticated role.</span><small>This console does not provide transfer controls.</small></div></div>
        <p className="operator-login-back"><a href="/">Return to customer banking</a></p>
      </div>
      <footer className="login-footer"><span>FinSentry compliance demonstration</span><span>Not a real bank service</span></footer>
    </section>
  </main>;
}
