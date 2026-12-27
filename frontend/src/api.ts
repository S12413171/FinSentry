export type LoginResponse = { access_token: string; token_type: "bearer"; expires_in: number; role: string };
export type CurrentUser = { username: string; role: string };
export type Account = { account_id: string; balance_minor: number; currency: string };
export type Transaction = { amount_minor: number; type: string; reference: string; created_at: string };
export type Grievance = { reference: string; status: string; category: string | null; escalated: boolean; simulated?: boolean };
export type TransferPreparation = {
  transfer_id: string; source_account: string; destination_account: string;
  amount_minor: number; status: string; expires_at: string; simulated: boolean;
};
export type TransferConfirmation = { transfer_id: string; status: string; amount_minor: number; simulated: boolean };
export type ChatResponse = {
  response: string; routing_source: string; intent: string; confidence: string;
  guardrail_verdict: string; workflow_status: string; obligations: string[];
  source_title: string | null; source_url: string | null; rate_provenance: string | null;
  actual_llm_calls: number; session_id: string;
};
export type RoutingMetrics = {
  total_requests: number; locally_resolved: number; allowed_requests: number;
  masked_requests: number; guardrail_blocked_requests: number; clarification_requests: number;
  authentication_required: number; escalations: number; blocked_requests: number;
  unresolved_requests: number; llm_fallback_eligible: number; actual_llm_api_calls: number;
  provider_successes: number; provider_failures: number; successful_local_knowledge: number;
  successful_local_calculators: number; successful_authorized_tools: number;
  output_blocked_provider_responses: number;
};
export type OperatorGrievance = { reference: string; status: string; category: string; escalated: boolean; created_at: string };
export type OperatorGrievanceDetail = {
  reference: string; category: string; description: string; status: string; escalated: boolean;
  account_id: string | null; status_history: { status: string; changed_at: string; actor: string }[];
};
export type GuardrailEvent = { request_id: string; direction: string; decision: string; policy_version: string; policy_ids: string[]; created_at: string };
export type OperatorAuditEvent = { event_id: string; event_type: string; occurred_at: string; reference_id: string | null; status: string | null; actor: string };
export type SystemHealth = { status: string; service: string };

const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? "/api/v1").replace(/\/$/, "");

export class ApiError extends Error {
  readonly status: number;
  readonly reasonCode: string;

  constructor(status: number, reasonCode: string, message: string) {
    super(message);
    this.status = status;
    this.reasonCode = reasonCode;
    this.name = "ApiError";
  }
}

export function notifySessionExpired() {
  window.dispatchEvent(new Event("finsentry:session-expired"));
}

async function request<T>(path: string, options: RequestInit = {}, token?: string): Promise<T> {
  const headers = new Headers(options.headers);
  if (options.body) headers.set("Content-Type", "application/json");
  if (token) headers.set("Authorization", `Bearer ${token}`);
  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, { ...options, headers });
  } catch {
    throw new ApiError(0, "NETWORK_ERROR", "FinSentry could not reach the banking service. Check that the backend is running and try again.");
  }
  if (!response.ok) {
    let reasonCode = "SERVICE_ERROR";
    try {
      const payload = await response.json() as { reason_code?: string; detail?: { reason_code?: string } | string };
      reasonCode = payload.reason_code ?? (typeof payload.detail === "object" ? payload.detail?.reason_code : undefined) ?? reasonCode;
    } catch { /* Keep the safe generic error. */ }
    if (response.status === 401 && token) notifySessionExpired();
    const messages: Record<string, string> = {
      INVALID_CREDENTIALS: "Those sign-in details could not be verified. Please try again.",
      AUTH_REQUIRED: "Your session has ended. Sign in again to continue.",
      ROLE_DENIED: "This account does not have access to this workspace.",
      INSUFFICIENT_FUNDS: "The available balance is not enough for this transfer.",
      DESTINATION_INVALID: "Enter a valid destination account reference different from the source account.",
      SOURCE_NOT_FOUND: "That source account is no longer available. Refresh your accounts and try again.",
      TRANSFER_LIMIT_EXCEEDED: "This amount exceeds the simulated transfer limit.",
      TRANSFER_EXPIRED: "This transfer preparation expired. Prepare it again to continue.",
      TRANSFER_ALREADY_CONFIRMED: "This transfer was already confirmed.",
      TRANSFER_NOT_COMPLETED: "The simulated transfer could not be completed. No partial balance change was saved.",
      GRIEVANCE_NOT_FOUND: "That grievance is not available in this session.",
      GRIEVANCE_NOT_REGISTERED: "The grievance could not be registered right now. Please try again.",
      STATUS_TRANSITION_DENIED: "That grievance status transition is not allowed from the current status.",
      STATUS_UPDATE_FAILED: "The grievance status could not be updated right now. Please try again.",
      GUARDRAIL_AUDIT_UNAVAILABLE: "The guardrail audit record could not be saved. Please try again.",
      SESSION_OWNERSHIP_DENIED: "This conversation session belongs to a different identity.",
      UNSAFE_DESCRIPTION: "Remove credentials or sensitive account details from the description and try again.",
      ACCOUNT_NOT_FOUND: "That account is not available in this customer session.",
      SAFE_VALIDATION_ERROR: "Some details need to be checked. Review the form and try again.",
    };
    throw new ApiError(response.status, reasonCode, messages[reasonCode] ?? (response.status >= 500
      ? "The banking service could not complete that request. Please try again shortly."
      : "That request could not be completed. Check the details and try again."));
  }
  return await response.json() as T;
}

const json = (body: unknown): RequestInit => ({ method: "POST", body: JSON.stringify(body) });

export const api = {
  login: (username: string, password: string) => request<LoginResponse>("/auth/login", json({ username, password })),
  me: (token: string) => request<CurrentUser>("/auth/me", {}, token),
  logout: (token: string) => request<{ status: string }>("/auth/logout", { method: "POST" }, token),
  accounts: (token: string) => request<{ accounts: Account[] }>("/accounts", {}, token),
  transactions: (token: string, accountId: string) => request<{ transactions: Transaction[] }>(`/accounts/${encodeURIComponent(accountId)}/transactions`, {}, token),
  chat: (token: string, text: string, sessionId?: string) => request<ChatResponse>("/chat", json({ text, ...(sessionId ? { session_id: sessionId } : {}) }), token),
  prepareTransfer: (token: string, sourceAccountId: string, destinationAccountId: string, amountMinor: number) => request<TransferPreparation>("/transfers/prepare", json({ source_account_id: sourceAccountId, destination_account_id: destinationAccountId, amount_minor: amountMinor }), token),
  confirmTransfer: (token: string, transferId: string, idempotencyKey: string) => request<TransferConfirmation>("/transfers/confirm", json({ transfer_id: transferId, confirmation: true, idempotency_key: idempotencyKey }), token),
  grievances: (token: string) => request<{ grievances: Grievance[] }>("/grievances", {}, token),
  grievance: (token: string, reference: string) => request<Grievance>(`/grievances/${encodeURIComponent(reference)}`, {}, token),
  createGrievance: (token: string, accountId: string, category: string, description: string) => request<Grievance>("/grievances", json({ account_id: accountId, category, description }), token),
  operatorMetrics: (token: string) => request<RoutingMetrics>("/chat/metrics", {}, token),
  operatorHealth: (token: string) => request<SystemHealth>("/operator/system-health", {}, token),
  operatorGrievances: (token: string, status?: string, category?: string) => {
    const query = new URLSearchParams();
    if (status) query.set("status", status);
    if (category) query.set("category", category);
    return request<{ grievances: OperatorGrievance[] }>(`/operator/grievances${query.size ? `?${query}` : ""}`, {}, token);
  },
  operatorGrievance: (token: string, reference: string) => request<OperatorGrievanceDetail>(`/operator/grievances/${encodeURIComponent(reference)}`, {}, token),
  updateOperatorGrievance: (token: string, reference: string, status: string) => request<Grievance>(`/operator/grievances/${encodeURIComponent(reference)}/status`, json({ status }), token),
  operatorGuardrailEvents: (token: string, decision?: string, policyId?: string) => {
    const query = new URLSearchParams({ limit: "100" });
    if (decision) query.set("decision", decision);
    if (policyId) query.set("policy_id", policyId);
    return request<{ events: GuardrailEvent[] }>(`/operator/guardrail-events?${query}`, {}, token);
  },
  operatorAuditEvents: (token: string) => request<{ events: OperatorAuditEvent[] }>("/operator/audit-events?limit=100", {}, token),
};
