import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { GuardrailEvent, OperatorAuditEvent, OperatorGrievance, OperatorGrievanceDetail, RoutingMetrics, SystemHealth } from "../../api";
import { api } from "../../api";
import { Icon } from "../../components/Icon";

type View = "overview" | "guardrails" | "grievances" | "audit";
const VIEWS: { id: View; label: string; icon: "grid" | "shield" | "support" | "receipt" }[] = [
  { id: "overview", label: "Overview", icon: "grid" },
  { id: "guardrails", label: "Guardrail monitoring", icon: "shield" },
  { id: "grievances", label: "Grievances", icon: "support" },
  { id: "audit", label: "Audit history", icon: "receipt" },
];
const NEXT_STATUSES: Record<string, string[]> = {
  SUBMITTED: ["UNDER_REVIEW", "ESCALATED"],
  UNDER_REVIEW: ["ESCALATED", "RESOLVED"],
  ESCALATED: ["UNDER_REVIEW", "RESOLVED"],
  RESOLVED: [],
};
const DECISIONS = ["ALLOW", "MASK", "BLOCK", "ESCALATE", "REQUIRE_AUTH"];
const STATUSES = ["SUBMITTED", "UNDER_REVIEW", "ESCALATED", "RESOLVED"];
const CATEGORIES = ["SERVICE", "TRANSACTION", "FRAUD", "OTHER"];

function dateTime(value: string) {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "Time unavailable" : new Intl.DateTimeFormat("en-IN", { dateStyle: "medium", timeStyle: "short" }).format(date);
}

function errorText(error: unknown) {
  return error instanceof Error ? error.message : "This operator data is unavailable right now.";
}

function StatusTag({ value }: { value: string }) {
  return <span className={`ops-status ops-status--${value.toLowerCase().replaceAll("_", "-")}`}>{value.replaceAll("_", " ")}</span>;
}

export default function OperatorConsole({ token, onSignOut }: { token: string; onSignOut: () => void }) {
  const [view, setView] = useState<View>("overview");
  const [metrics, setMetrics] = useState<RoutingMetrics | null>(null);
  const [metricsError, setMetricsError] = useState("");
  const [health, setHealth] = useState<SystemHealth | null>(null);
  const [healthError, setHealthError] = useState("");
  const [overviewGuardrails, setOverviewGuardrails] = useState<GuardrailEvent[]>([]);
  const [guardrails, setGuardrails] = useState<GuardrailEvent[]>([]);
  const [guardrailError, setGuardrailError] = useState("");
  const [decisionFilter, setDecisionFilter] = useState("");
  const [policyFilter, setPolicyFilter] = useState("");
  const [grievances, setGrievances] = useState<OperatorGrievance[]>([]);
  const [grievanceError, setGrievanceError] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("");
  const [selected, setSelected] = useState<OperatorGrievanceDetail | null>(null);
  const [auditEvents, setAuditEvents] = useState<OperatorAuditEvent[]>([]);
  const [auditError, setAuditError] = useState("");
  const [auditSearch, setAuditSearch] = useState("");
  const [auditType, setAuditType] = useState("");
  const [busy, setBusy] = useState("");
  const activeGuardrailFilter = useRef({ decision: "", policy: "" });

  const loadOverview = useCallback(async () => {
    const [metricResult, healthResult, guardrailResult, auditResult] = await Promise.allSettled([
      api.operatorMetrics(token), api.operatorHealth(token), api.operatorGuardrailEvents(token), api.operatorAuditEvents(token),
    ]);
    if (metricResult.status === "fulfilled") { setMetrics(metricResult.value); setMetricsError(""); }
    else { setMetrics(null); setMetricsError(errorText(metricResult.reason)); }
    if (healthResult.status === "fulfilled") { setHealth(healthResult.value); setHealthError(""); }
    else { setHealth(null); setHealthError(errorText(healthResult.reason)); }
    const filtering = Boolean(activeGuardrailFilter.current.decision || activeGuardrailFilter.current.policy.trim());
    if (guardrailResult.status === "fulfilled") { setOverviewGuardrails(guardrailResult.value.events); if (!filtering) { setGuardrails(guardrailResult.value.events); setGuardrailError(""); } }
    else { setOverviewGuardrails([]); if (!filtering) { setGuardrails([]); setGuardrailError(errorText(guardrailResult.reason)); } }
    if (auditResult.status === "fulfilled") { setAuditEvents(auditResult.value.events); setAuditError(""); }
    else { setAuditEvents([]); setAuditError(errorText(auditResult.reason)); }
  }, [token]);

  const loadGrievances = useCallback(async () => {
    setGrievanceError("");
    try {
      const result = await api.operatorGrievances(token, statusFilter || undefined, categoryFilter || undefined);
      setGrievances(result.grievances);
    } catch (error) {
      setGrievances([]);
      setGrievanceError(errorText(error));
    }
  }, [categoryFilter, statusFilter, token]);

  useEffect(() => { void loadOverview(); }, [loadOverview]);
  useEffect(() => { void loadGrievances(); }, [loadGrievances]);

  async function openGrievance(reference: string) {
    setBusy(reference);
    setGrievanceError("");
    try { setSelected(await api.operatorGrievance(token, reference)); }
    catch (error) { setGrievanceError(errorText(error)); }
    finally { setBusy(""); }
  }

  async function setGrievanceStatus(status: string) {
    if (!selected) return;
    setBusy(selected.reference);
    setGrievanceError("");
    try {
      await api.updateOperatorGrievance(token, selected.reference, status);
      setSelected(await api.operatorGrievance(token, selected.reference));
      await Promise.all([loadGrievances(), loadOverview()]);
    } catch (error) { setGrievanceError(errorText(error)); }
    finally { setBusy(""); }
  }

  async function loadFilteredGuardrails(nextDecision = decisionFilter, nextPolicy = policyFilter) {
    activeGuardrailFilter.current = { decision: nextDecision, policy: nextPolicy };
    setGuardrailError("");
    try { setGuardrails((await api.operatorGuardrailEvents(token, nextDecision || undefined, nextPolicy.trim() || undefined)).events); }
    catch (error) { setGuardrails([]); setGuardrailError(errorText(error)); }
  }

  const recentActivity = useMemo(() => [
    ...overviewGuardrails.map((event) => ({ id: event.request_id, at: event.created_at, title: `Guardrail ${event.decision.toLowerCase().replaceAll("_", " ")}`, detail: event.policy_ids.length ? event.policy_ids.join(" · ") : "No policy matched" })),
    ...auditEvents.map((event) => ({ id: event.event_id, at: event.occurred_at, title: event.event_type.replaceAll("_", " ").toLowerCase(), detail: [event.reference_id, event.status, event.actor].filter(Boolean).join(" · ") })),
  ].sort((a, b) => new Date(b.at).getTime() - new Date(a.at).getTime()).slice(0, 6), [auditEvents, overviewGuardrails]);

  const visibleAudit = useMemo(() => auditEvents.filter((event) => {
    const matchesType = !auditType || event.event_type.startsWith(auditType);
    const search = `${event.event_id} ${event.event_type} ${event.reference_id ?? ""} ${event.status ?? ""} ${event.actor}`.toLowerCase();
    return matchesType && search.includes(auditSearch.toLowerCase().trim());
  }), [auditEvents, auditSearch, auditType]);

  const pageTitle = VIEWS.find((item) => item.id === view)?.label ?? "Overview";
  const metricCards: { label: string; value: number | null; note: string }[] = [
    { label: "Total requests", value: metrics?.total_requests ?? null, note: "Since this backend process started" },
    { label: "Allowed requests", value: metrics?.allowed_requests ?? null, note: "Input policy allowed or masked" },
    { label: "Blocked requests", value: metrics?.guardrail_blocked_requests ?? null, note: "Input policy blocked" },
    { label: "Escalated requests", value: metrics?.escalations ?? null, note: "Routed to human support" },
    { label: "Masked requests", value: metrics?.masked_requests ?? null, note: "Sensitive input detected" },
  ];

  return <div className="operator-shell">
    <aside className="operator-sidebar">
      <a className="brand-lockup" href="/operator" aria-label="FinSentry compliance overview"><span className="brand-lockup__monogram">F</span><span><strong>FinSentry</strong><small>Compliance operations</small></span></a>
      <span className="operator-sidebar__label">CONTROL ROOM</span>
      <nav className="operator-nav" aria-label="Compliance console navigation">
        {VIEWS.map((item) => <button key={item.id} type="button" className={view === item.id ? "is-active" : ""} aria-label={item.label} title={item.label} aria-current={view === item.id ? "page" : undefined} onClick={() => setView(item.id)}><Icon name={item.icon} size={18} /><span>{item.label}</span></button>)}
      </nav>
      <div className="operator-sidebar__foot"><span className="operator-role-badge"><Icon name="lock" size={14} />Authenticated operator</span><button type="button" className="operator-logout" onClick={onSignOut}><Icon name="arrow-up-right" size={16} />Sign out</button></div>
    </aside>
    <div className="operator-main">
      <header className="operator-topbar"><div><span>COMPLIANCE OPERATIONS</span><i>/</i><strong>{pageTitle}</strong></div><div className="operator-topbar__right"><span className={`system-health-chip${health?.status === "ok" ? " is-online" : " is-unavailable"}`}><i />{healthError ? "Health unavailable" : health?.status === "ok" ? "Backend available" : "Checking backend"}</span><button type="button" className="operator-topbar-signout" onClick={onSignOut}>Sign out</button></div></header>
      <main className="operator-content">
        <header className="operator-page-heading"><div><span className="eyebrow">RESTRICTED WORKSPACE</span><h1>{pageTitle}</h1><p>Operational evidence and case activity for compliance review.</p></div><button className="ops-refresh" type="button" aria-label="Refresh data" title="Refresh data" onClick={() => { void loadOverview(); void loadGrievances(); }}><Icon name="refresh" size={16} />Refresh data</button></header>
        {view === "overview" && <section className="ops-view" aria-label="Operations overview">
          <div className="system-health-banner"><span className={`system-health-banner__dot${health?.status === "ok" ? " is-online" : ""}`} /><div><strong>System health</strong><span>{healthError ? healthError : health ? `${health.service} reports ${health.status}.` : "Health status is being checked."}</span></div><span className={`ops-status${health?.status === "ok" ? " ops-status--allow" : " ops-status--unavailable"}`}>{healthError ? "UNAVAILABLE" : health?.status?.toUpperCase() ?? "CHECKING"}</span></div>
          {metricsError && <div className="ops-unavailable" role="status"><Icon name="info" size={17} /><span>Operational metrics unavailable: {metricsError}</span></div>}
          <div className="ops-metric-grid">{metricCards.map((card) => <article className="ops-metric" key={card.label}><span>{card.label}</span><strong>{card.value === null ? "—" : card.value.toLocaleString("en-IN")}</strong><small>{card.value === null ? "Data unavailable" : card.note}</small></article>)}</div>
          <div className="ops-overview-lower"><section className="ops-panel"><div className="ops-panel-heading"><div><span className="eyebrow">RECENT RECORDS</span><h2>System activity</h2></div><button type="button" className="ops-text-button" onClick={() => setView("audit")}>View audit history <Icon name="arrow-up-right" size={14} /></button></div>
            {guardrailError && auditError ? <div className="ops-empty">Activity records unavailable.</div> : recentActivity.length ? <ul className="ops-activity-list">{recentActivity.map((event) => <li key={event.id}><span className="ops-activity-mark"><Icon name={event.id.startsWith("GRIEVANCE") || event.id.startsWith("SECURITY") ? "receipt" : "shield"} size={15} /></span><div><strong>{event.title}</strong><span>{event.detail || "Recorded event"}</span></div><time>{dateTime(event.at)}</time></li>)}</ul> : <div className="ops-empty">No activity records are available yet.</div>}</section>
            <section className="ops-panel ops-health-detail"><div className="ops-panel-heading"><div><span className="eyebrow">SERVICE CHECK</span><h2>Backend availability</h2></div><Icon name="shield" size={20} /></div><p>{healthError ? "The authenticated health endpoint could not be reached." : health ? "This status reflects the backend liveness endpoint." : "Waiting for the authenticated health response."}</p><span className="ops-small-note">Chat counters are process-local and reset when the backend restarts.</span></section></div>
        </section>}
        {view === "guardrails" && <section className="ops-view ops-panel" aria-label="Guardrail event monitoring"><div className="ops-panel-heading"><div><span className="eyebrow">INPUT ENFORCEMENT</span><h2>Guardrail events</h2><p>Metadata only: no prompts, credentials, or account details are stored in this event stream.</p></div><span className="ops-record-count">{guardrails.length} records</span></div>
          <div className="ops-filters"><label>Decision<select value={decisionFilter} onChange={(event) => { setDecisionFilter(event.target.value); void loadFilteredGuardrails(event.target.value, policyFilter); }}><option value="">All decisions</option>{DECISIONS.map((decision) => <option key={decision}>{decision}</option>)}</select></label><label>Policy ID<input value={policyFilter} onChange={(event) => setPolicyFilter(event.target.value.toUpperCase())} onKeyDown={(event) => { if (event.key === "Enter") void loadFilteredGuardrails(); }} placeholder="e.g. PII-001" /></label><button type="button" className="ops-filter-button" onClick={() => void loadFilteredGuardrails()}>Apply filters</button><button type="button" className="ops-reset-button" onClick={() => { setDecisionFilter(""); setPolicyFilter(""); void loadFilteredGuardrails("", ""); }}>Clear</button></div>
          {guardrailError ? <div className="ops-unavailable" role="alert">{guardrailError}</div> : guardrails.length ? <div className="ops-table-wrap"><table className="ops-table"><thead><tr><th>Timestamp</th><th>Decision</th><th>Policy identifiers</th><th>Direction</th><th>Request ID</th><th>Policy version</th></tr></thead><tbody>{guardrails.map((event) => <tr key={event.request_id}><td>{dateTime(event.created_at)}</td><td><StatusTag value={event.decision} /></td><td>{event.policy_ids.length ? <div className="ops-policy-list">{event.policy_ids.map((policy) => <code key={policy}>{policy}</code>)}</div> : <span className="ops-muted">No policy matched</span>}</td><td>{event.direction}</td><td><code className="ops-request-id">{event.request_id}</code></td><td>{event.policy_version}</td></tr>)}</tbody></table></div> : <div className="ops-empty">No guardrail events match these filters.</div>}
        </section>}
        {view === "grievances" && <section className="ops-view ops-panel" aria-label="Grievance management"><div className="ops-panel-heading"><div><span className="eyebrow">CUSTOMER SUPPORT CASES</span><h2>Grievances</h2><p>Customer-visible case references, sanitized descriptions, and audited status transitions.</p></div><span className="ops-record-count">{grievances.length} records</span></div>
          <div className="ops-filters"><label>Status<select value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)}><option value="">All statuses</option>{STATUSES.map((status) => <option key={status}>{status}</option>)}</select></label><label>Category<select value={categoryFilter} onChange={(event) => setCategoryFilter(event.target.value)}><option value="">All categories</option>{CATEGORIES.map((category) => <option key={category}>{category}</option>)}</select></label><button type="button" className="ops-filter-button" onClick={() => void loadGrievances()}>Apply filters</button><button type="button" className="ops-reset-button" onClick={() => { setStatusFilter(""); setCategoryFilter(""); }}>Clear</button></div>
          {grievanceError && <div className="ops-unavailable" role="alert">{grievanceError}</div>}
          <div className="ops-grievance-layout"><div className="ops-table-wrap"><table className="ops-table"><thead><tr><th>Reference</th><th>Category</th><th>Status</th><th>Submitted</th><th /></tr></thead><tbody>{grievances.map((item) => <tr key={item.reference} className={selected?.reference === item.reference ? "is-selected" : ""}><td><code>{item.reference}</code></td><td>{item.category}</td><td><StatusTag value={item.status} /></td><td>{dateTime(item.created_at)}</td><td><button type="button" className="ops-review-button" disabled={busy === item.reference} onClick={() => void openGrievance(item.reference)}>Review</button></td></tr>)}</tbody></table>{!grievanceError && grievances.length === 0 && <div className="ops-empty">No grievances match these filters.</div>}</div>
            {selected && <aside className="ops-case-detail" aria-label={`Grievance ${selected.reference} details`}><div className="ops-panel-heading"><div><span className="eyebrow">CASE DETAIL</span><h3>{selected.reference}</h3></div><button type="button" className="ops-close" aria-label="Close case detail" onClick={() => setSelected(null)}><Icon name="close" size={17} /></button></div><div className="ops-case-meta"><span>{selected.category}</span><StatusTag value={selected.status} />{selected.escalated && selected.status !== "ESCALATED" && <StatusTag value="ESCALATED" />}</div><p className="ops-case-description">{selected.description}</p><div className="ops-case-actions"><strong>Available status actions</strong>{(NEXT_STATUSES[selected.status] ?? []).length ? NEXT_STATUSES[selected.status].map((status) => <button key={status} type="button" disabled={busy === selected.reference} onClick={() => void setGrievanceStatus(status)}>{busy === selected.reference ? "Saving…" : `Move to ${status.replaceAll("_", " ")}`}</button>) : <span>This case has no further status transitions.</span>}</div><div className="ops-case-history"><strong>Audited status history</strong>{selected.status_history.length ? selected.status_history.map((event, index) => <div key={`${event.changed_at}-${index}`}><i /><span><b>{event.status.replaceAll("_", " ")}</b><small>{event.actor === "SYSTEM" ? "System" : event.actor === "CUSTOMER" ? "Customer" : "Compliance operator"} · {dateTime(event.changed_at)}</small></span></div>) : <span>No status history is available.</span>}</div></aside>}
          </div>
        </section>}
        {view === "audit" && <section className="ops-view ops-panel" aria-label="Audit history"><div className="ops-panel-heading"><div><span className="eyebrow">SECURITY AND CASE ACTIVITY</span><h2>Audit history</h2><p>Recent authentication events and grievance status changes. No password or token data is returned.</p></div><span className="ops-record-count">{visibleAudit.length} records</span></div>
          <div className="ops-filters"><label>Event type<select value={auditType} onChange={(event) => setAuditType(event.target.value)}><option value="">All activity</option><option value="LOGIN_">Authentication</option><option value="GRIEVANCE_">Grievances</option></select></label><label className="ops-audit-search">Search<input value={auditSearch} onChange={(event) => setAuditSearch(event.target.value)} placeholder="Reference, event, status" /></label></div>
          {auditError ? <div className="ops-unavailable" role="alert">{auditError}</div> : visibleAudit.length ? <div className="ops-table-wrap"><table className="ops-table"><thead><tr><th>Timestamp</th><th>Event</th><th>Reference</th><th>Status</th><th>Actor category</th></tr></thead><tbody>{visibleAudit.map((event) => <tr key={event.event_id}><td>{dateTime(event.occurred_at)}</td><td>{event.event_type.replaceAll("_", " ")}</td><td>{event.reference_id ? <code>{event.reference_id}</code> : <span className="ops-muted">—</span>}</td><td>{event.status ? <StatusTag value={event.status} /> : <span className="ops-muted">—</span>}</td><td>{event.actor}</td></tr>)}</tbody></table></div> : <div className="ops-empty">No audit records match this filter.</div>}
        </section>}
      </main>
    </div>
  </div>;
}
