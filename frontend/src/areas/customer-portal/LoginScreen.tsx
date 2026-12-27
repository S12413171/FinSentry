import { useState } from "react";
import type { FormEvent } from "react";
import { Icon } from "../../components/Icon";

type LoginScreenProps = {
  onSubmit: (event: FormEvent<HTMLFormElement>) => void;
  pending: boolean;
  error: string;
  notice: string;
};

export default function LoginScreen({ onSubmit, pending, error, notice }: LoginScreenProps) {
  const [showPassword, setShowPassword] = useState(false);

  return (
    <main className="login-page login-page--signature">
      <section className="login-story">
        <a className="brand-lockup brand-lockup--light" href="#signin" aria-label="FinSentry customer banking">
          <span className="brand-lockup__monogram">F</span>
          <span><strong>FinSentry</strong><small>Customer banking</small></span>
        </a>

        <div className="login-story__message">
          <span className="eyebrow eyebrow--light">A clearer view of your finances</span>
          <h1>Banking with<br /><em>more clarity.</em></h1>
          <p>Every answer follows a clear path. Every action asks for your review. Your customer demonstration is designed around understanding and control.</p>
          <div className="login-story__rule"><span /> Local knowledge first <i>·</i> Guardrails always</div>
        </div>

        <div className="login-visual" aria-hidden="true">
          <div className="login-visual__orbit login-visual__orbit--one" />
          <div className="login-visual__orbit login-visual__orbit--two" />
          <div className="login-visual__core"><span>F</span><i /><b /></div>
          <div className="login-visual__signal login-visual__signal--top">LOCAL-FIRST <strong>●</strong></div>
          <div className="login-visual__signal login-visual__signal--bottom"><Icon name="shield" size={16} /> SAFEGUARDS ACTIVE</div>
        </div>

        <div className="login-principles" aria-label="FinSentry product principles">
          <div><span className="principle-icon"><Icon name="shield" size={17} /></span><strong>Protected</strong><small>Deterministic safeguards</small></div>
          <div><span className="principle-icon"><Icon name="spark" size={17} /></span><strong>Grounded</strong><small>Local-first answers</small></div>
          <div><span className="principle-icon"><Icon name="transfer" size={17} /></span><strong>Deliberate</strong><small>Confirm before action</small></div>
        </div>
        <div className="login-story__foot"><span>FINANCIAL CONVERSATIONS, THOUGHTFULLY GUARDED</span><span>LOCAL DEMONSTRATION</span></div>
      </section>

      <section className="login-side" id="signin">
        <div className="login-side__top"><span className="eyebrow">CUSTOMER ACCESS</span><span className="local-status"><i /> Local demo</span></div>
        <div className="login-panel">
          <div className="login-panel__heading">
            <span className="login-panel__icon"><Icon name="wallet" size={22} /></span>
            <div><span className="eyebrow">YOUR CUSTOMER SPACE</span><h2>Welcome back.</h2></div>
          </div>
          <p className="login-panel__intro">Sign in to see your accounts, ask FinSentry, or manage a support request.</p>

          {notice && <div className="notice-banner" role="status"><Icon name="info" size={17} />{notice}</div>}
          <form className="login-form" onSubmit={onSubmit}>
            <label htmlFor="login-username">Username</label>
            <div className="field-with-icon"><Icon name="message" size={17} /><input id="login-username" name="username" autoComplete="username" required maxLength={80} placeholder="demo.customer" /></div>

            <label htmlFor="login-password">Password</label>
            <div className="field-with-icon field-with-action"><Icon name="lock" size={17} /><input id="login-password" name="password" type={showPassword ? "text" : "password"} autoComplete="current-password" required maxLength={256} placeholder="Enter your password" /><button type="button" onClick={() => setShowPassword((value) => !value)} aria-label={showPassword ? "Hide password" : "Show password"}><Icon name={showPassword ? "eye-off" : "eye"} size={17} /></button></div>

            {error && <div className="form-alert" role="alert"><Icon name="info" size={16} />{error}</div>}
            <button className="button button-primary login-submit" type="submit" disabled={pending}>
              {pending ? <><span className="button-spinner" />Checking credentials…</> : <>Sign in to customer banking <Icon name="arrow-right" size={18} /></>}
            </button>
          </form>

          <div className="demo-account">
            <div className="demo-account__head"><span className="eyebrow">DEMO CUSTOMER</span><span className="demo-account__badge">PRIMARY ACCESS</span></div>
            <div className="demo-account__credentials"><span>Username</span><strong>demo.customer</strong><span>Default password</span><strong>DemoCustomer-2026!</strong></div>
            <p>Defaults may differ if demo passwords were changed before the first seed.</p>
          </div>

          <div className="operator-note">
            <span className="operator-note__icon"><Icon name="shield" size={18} /></span>
            <div><strong>Compliance operator access</strong><span>Operator sign-in opens a separate role-restricted workspace.</span><small>Customer accounts cannot enter the operator console.</small></div>
            <a className="operator-note__tag" href="/operator">OPERATOR SIGN IN</a>
          </div>

          <div className="login-assurance"><Icon name="lock" size={14} /><span>Passwords are sent only to the configured authentication API. All demo banking data is synthetic.</span></div>
        </div>
        <footer className="login-footer"><span>FinSentry customer demonstration</span><span>Not a real bank service</span></footer>
      </section>
    </main>
  );
}
