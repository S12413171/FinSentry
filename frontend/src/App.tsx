import { useCallback, useEffect, useState } from "react";
import type { FormEvent } from "react";
import { api, ApiError } from "./api";
import type { CurrentUser } from "./api";
import CustomerPortal from "./areas/customer-portal/CustomerPortal";
import LoginScreen from "./areas/customer-portal/LoginScreen";
import OperatorConsole from "./areas/operator-console/OperatorConsole";
import OperatorLoginScreen from "./areas/operator-console/OperatorLoginScreen";

type Session = { token: string; expiresAt: number };
const CUSTOMER_SESSION_KEY = "finsentry.customer.session.v1";
const OPERATOR_SESSION_KEY = "finsentry.operator.session.v1";
const IS_OPERATOR_ROUTE = window.location.pathname === "/operator" || window.location.pathname.startsWith("/operator/");
const SESSION_KEY = IS_OPERATOR_ROUTE ? OPERATOR_SESSION_KEY : CUSTOMER_SESSION_KEY;

function storedSession(key: string): Session | null {
  try {
    const saved = sessionStorage.getItem(key);
    if (!saved) return null;
    const value = JSON.parse(saved) as Session;
    if (!value.token || value.expiresAt <= Date.now()) {
      sessionStorage.removeItem(key);
      return null;
    }
    return value;
  } catch {
    sessionStorage.removeItem(key);
    return null;
  }
}

function messageFor(error: unknown) {
  return error instanceof ApiError
    ? error.message
    : "The request could not be completed. Please try again.";
}

export default function App() {
  const [session, setSession] = useState<Session | null>(() => storedSession(SESSION_KEY));
  const [user, setUser] = useState<CurrentUser | null>(null);
  const [checking, setChecking] = useState(Boolean(session));
  const [signingIn, setSigningIn] = useState(false);
  const [loginError, setLoginError] = useState("");
  const [notice, setNotice] = useState("");

  const clearSession = useCallback((reason = "") => {
    sessionStorage.removeItem(SESSION_KEY);
    setSession(null);
    setUser(null);
    setChecking(false);
    setNotice(reason);
  }, []);

  useEffect(() => {
    const expire = () => clearSession("Your session ended. Sign in again to continue.");
    window.addEventListener("finsentry:session-expired", expire);
    return () => window.removeEventListener("finsentry:session-expired", expire);
  }, [clearSession]);

  useEffect(() => {
    if (!session) return;
    let mounted = true;
    const remaining = session.expiresAt - Date.now();
    if (remaining <= 0) {
      clearSession("Your session expired. Please sign in again.");
      return;
    }
    const timer = window.setTimeout(
      () => clearSession("Your session expired. Please sign in again."),
      remaining,
    );
    api.me(session.token)
      .then((current) => {
        if (!mounted) return;
        const expectedRole = IS_OPERATOR_ROUTE ? "COMPLIANCE_OPERATOR" : "CUSTOMER";
        if (current.role !== expectedRole) {
          clearSession(IS_OPERATOR_ROUTE ? "This account does not have compliance operator access." : "This is the customer portal. Operator access is separate.");
          return;
        }
        setUser(current);
        setChecking(false);
      })
      .catch((error: unknown) => {
        if (!mounted || (error instanceof ApiError && error.status === 401)) return;
        clearSession(messageFor(error));
      });
    return () => {
      mounted = false;
      window.clearTimeout(timer);
    };
  }, [session, clearSession]);

  async function signIn(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (signingIn) return;
    setSigningIn(true);
    setLoginError("");
    setNotice("");
    const form = new FormData(event.currentTarget);
    const username = String(form.get("username") ?? "").trim();
    const password = String(form.get("password") ?? "");
    try {
      const result = await api.login(username, password);
      const expectedRole = IS_OPERATOR_ROUTE ? "COMPLIANCE_OPERATOR" : "CUSTOMER";
      if (result.role !== expectedRole) {
        await api.logout(result.access_token).catch(() => undefined);
        setLoginError(IS_OPERATOR_ROUTE ? "This account does not have compliance operator access." : "Operator accounts must sign in through the separate compliance console.");
        return;
      }
      const next = {
        token: result.access_token,
        expiresAt: Date.now() + result.expires_in * 1000,
      };
      sessionStorage.setItem(SESSION_KEY, JSON.stringify(next));
      setChecking(true);
      setSession(next);
    } catch (error) {
      setLoginError(messageFor(error));
    } finally {
      setSigningIn(false);
    }
  }

  async function signOut() {
    const current = session;
    clearSession("You are signed out.");
    if (current) await api.logout(current.token).catch(() => undefined);
  }

  if (checking) {
    return <main className="session-check"><div className="session-check__seal">F</div><span className="eyebrow">{IS_OPERATOR_ROUTE ? "COMPLIANCE OPERATOR SESSION" : "SECURE CUSTOMER SESSION"}</span><p>Checking your sign-in…</p></main>;
  }
  if (!session || !user) {
    return IS_OPERATOR_ROUTE
      ? <OperatorLoginScreen onSubmit={signIn} pending={signingIn} error={loginError} notice={notice} />
      : <LoginScreen onSubmit={signIn} pending={signingIn} error={loginError} notice={notice} />;
  }
  return IS_OPERATOR_ROUTE
    ? <OperatorConsole token={session.token} onSignOut={signOut} />
    : <CustomerPortal token={session.token} user={user} onSignOut={signOut} />;
}
