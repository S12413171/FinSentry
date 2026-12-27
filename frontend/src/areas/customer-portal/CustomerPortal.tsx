import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "../../api";
import type { Account, CurrentUser, Grievance, Transaction } from "../../api";
import { Icon, type IconName } from "../../components/Icon";
import AssistantPage from "./pages/AssistantPage";
import OverviewPage from "./pages/OverviewPage";
import SupportPage from "./pages/SupportPage";
import TransferPage from "./pages/TransferPage";
import type { PortalView } from "./portal-types";

const NAV_ITEMS: { id: PortalView; label: string; icon: IconName }[] = [
  { id: "overview", label: "Overview", icon: "grid" },
  { id: "assistant", label: "Assistant", icon: "spark" },
  { id: "transfer", label: "Transfers", icon: "transfer" },
  { id: "support", label: "Support", icon: "support" },
];

function pageDate() {
  return new Intl.DateTimeFormat("en-IN", { weekday: "short", day: "numeric", month: "short" }).format(new Date());
}

export default function CustomerPortal({ token, user, onSignOut }: { token: string; user: CurrentUser; onSignOut: () => void }) {
  const [view, setView] = useState<PortalView>("overview");
  const [accounts, setAccounts] = useState<Account[]>([]);
  const [transactions, setTransactions] = useState<Transaction[]>([]);
  const [grievances, setGrievances] = useState<Grievance[]>([]);
  const [selectedAccount, setSelectedAccount] = useState("");
  const [loading, setLoading] = useState(true);
  const [activityLoading, setActivityLoading] = useState(false);
  const [loadError, setLoadError] = useState("");
  const [refreshKey, setRefreshKey] = useState(0);
  const activityRequest = useRef(0);

  const loadWorkspace = useCallback(async () => {
    setLoading(true);
    setLoadError("");
    try {
      const [accountResponse, grievanceResponse] = await Promise.all([
        api.accounts(token),
        api.grievances(token),
      ]);
      setAccounts(accountResponse.accounts);
      setGrievances(grievanceResponse.grievances);
      setSelectedAccount((current) => accountResponse.accounts.some((item) => item.account_id === current)
        ? current
        : accountResponse.accounts[0]?.account_id ?? "");
    } catch (error) {
      setLoadError(error instanceof Error ? error.message : "Your account overview could not be loaded.");
    } finally {
      setLoading(false);
    }
  }, [token, refreshKey]);

  useEffect(() => { void loadWorkspace(); }, [loadWorkspace]);

  useEffect(() => {
    const requestId = ++activityRequest.current;
    if (!selectedAccount) {
      setTransactions([]);
      return;
    }
    setActivityLoading(true);
    api.transactions(token, selectedAccount)
      .then((result) => {
        if (requestId === activityRequest.current) setTransactions(result.transactions);
      })
      .catch((error: unknown) => {
        if (requestId === activityRequest.current) {
          setLoadError(error instanceof Error ? error.message : "Recent activity could not be loaded.");
        }
      })
      .finally(() => {
        if (requestId === activityRequest.current) setActivityLoading(false);
      });
  }, [token, selectedAccount]);

  const refresh = () => setRefreshKey((value) => value + 1);
  const chooseAccount = (accountId: string) => setSelectedAccount(accountId);
  const heading = NAV_ITEMS.find((item) => item.id === view)?.label ?? "Overview";

  return (
    <div className={`portal-shell${view === "assistant" ? " portal-shell--assistant" : ""}`}>
      <aside className="portal-sidebar">
        <a className="brand-lockup" href="#overview" aria-label="FinSentry overview" onClick={() => setView("overview")}>
          <span className="brand-lockup__monogram">F</span>
          <span><strong>FinSentry</strong><small>Customer banking</small></span>
        </a>
        <div className="portal-sidebar__label">YOUR FINANCES</div>
        <nav className="portal-nav" aria-label="Customer navigation">
          {NAV_ITEMS.map((item, index) => (
            <button key={item.id} className={`portal-nav__item${view === item.id ? " is-active" : ""}`} onClick={() => setView(item.id)} aria-current={view === item.id ? "page" : undefined}>
              <Icon name={item.icon} size={18} /><span>{item.label}</span><span className="portal-nav__index">0{index + 1}</span>
              {item.id === "support" && grievances.length > 0 && <span className="portal-nav__count">{grievances.length}</span>}
            </button>
          ))}
        </nav>
        <div className="portal-sidebar__bottom">
          <div className="demo-status"><span className="demo-status__dot" /><span><strong>Demo environment</strong><small>Fictional customer data</small></span></div>
          <div className="sidebar-account"><span className="sidebar-account__avatar">{user.username.slice(0, 1).toUpperCase()}</span><span><strong>{user.username}</strong><small>Customer account</small></span><button type="button" className="sidebar-account__logout" onClick={onSignOut} aria-label="Sign out" title="Sign out"><Icon name="arrow-up-right" size={16} /></button></div>
        </div>
      </aside>

      <div className="portal-main">
        <header className="portal-topbar">
          <div className="portal-topbar__crumb"><span>PERSONAL BANKING</span><i>/</i><strong>{heading}</strong></div>
          <div className="portal-topbar__right"><span className="portal-topbar__date"><Icon name="calendar" size={15} />{pageDate()}</span><span className="session-chip"><Icon name="lock" size={14} />Session protected</span><button className="topbar-signout" onClick={onSignOut}>Sign out</button></div>
        </header>

        <main className="portal-content">
          {loadError && <div className="portal-alert" role="alert"><Icon name="info" size={18} /><span>{loadError}</span><button type="button" onClick={() => { setLoadError(""); refresh(); }}><Icon name="refresh" size={15} /> Retry</button></div>}
          <section hidden={view !== "overview"}><OverviewPage user={user} accounts={accounts} transactions={transactions} selectedAccount={selectedAccount} loading={loading} activityLoading={activityLoading} loadError={loadError} onRetry={refresh} onSelectAccount={chooseAccount} onNavigate={setView} token={token} onRefresh={refresh} /></section>
          <section hidden={view !== "assistant"}><AssistantPage token={token} /></section>
          <section hidden={view !== "transfer"}><TransferPage token={token} accounts={accounts} onNavigate={setView} onRefresh={refresh} /></section>
          <section hidden={view !== "support"}><SupportPage token={token} accounts={accounts} grievances={grievances} onNavigate={setView} onRefresh={refresh} /></section>
          <footer className="portal-footer"><span>FinSentry · Customer demonstration</span><span><Icon name="shield" size={13} />Synthetic records · No real payment rails</span></footer>
        </main>
      </div>

      <nav className="mobile-nav" aria-label="Customer navigation">
        {NAV_ITEMS.map((item) => <button key={item.id} className={view === item.id ? "is-active" : ""} onClick={() => setView(item.id)} aria-current={view === item.id ? "page" : undefined}><Icon name={item.icon} size={19} /><span>{item.label}</span></button>)}
      </nav>
    </div>
  );
}
