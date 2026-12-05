// Typed API client for the Inclusion FastAPI backend (/api/v1).
// The bearer token is kept in sessionStorage (demo only); identity is derived server-side.

export const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api/v1";
const TOKEN_KEY = "inclusion.token";
const ROLE_KEY = "inclusion.role";

export class ApiError extends Error {
  constructor(public status: number, message: string, public code?: string, public details?: unknown) {
    super(message);
  }
}

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.sessionStorage.getItem(TOKEN_KEY);
}

export function getRole(): string | null {
  if (typeof window === "undefined") return null;
  return window.sessionStorage.getItem(ROLE_KEY);
}

export function setSession(token: string, role: string) {
  window.sessionStorage.setItem(TOKEN_KEY, token);
  window.sessionStorage.setItem(ROLE_KEY, role);
}

export function clearSession() {
  window.sessionStorage.removeItem(TOKEN_KEY);
  window.sessionStorage.removeItem(ROLE_KEY);
}

async function parseError(res: Response): Promise<ApiError> {
  let message = `${res.status} ${res.statusText}`;
  let code: string | undefined;
  let details: unknown;
  try {
    const body = await res.json();
    if (body?.error) {
      message = body.error.message;
      code = body.error.code;
      details = body.error.details;
    } else if (typeof body?.detail === "string") {
      message = body.detail;
    } else if (Array.isArray(body?.detail)) {
      message = body.detail.map((d: { loc?: string[]; msg: string }) => `${(d.loc ?? []).slice(1).join(".")}: ${d.msg}`).join("; ");
    }
  } catch {
    /* non-JSON error body */
  }
  return new ApiError(res.status, message, code, details);
}

export async function api<T = unknown>(path: string, init: RequestInit & { json?: unknown } = {}): Promise<T> {
  const headers = new Headers(init.headers);
  const token = getToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  let body = init.body;
  if (init.json !== undefined) {
    headers.set("Content-Type", "application/json");
    body = JSON.stringify(init.json);
  }
  const res = await fetch(`${API_BASE}${path}`, { ...init, headers, body });
  if (!res.ok) throw await parseError(res);
  const type = res.headers.get("content-type") ?? "";
  return (type.includes("application/json") ? res.json() : res.text()) as Promise<T>;
}

export async function login(email: string, password: string) {
  const out = await api<{ access_token: string; role: string }>("/auth/login", { method: "POST", json: { email, password } });
  setSession(out.access_token, out.role);
  return out;
}

export async function uploadFile(file: File, sourceKind: string) {
  const form = new FormData();
  form.append("file", file);
  form.append("source_kind", sourceKind);
  return api<ImportBatch>("/imports/files", { method: "POST", body: form });
}

/** Fetch an authenticated HTML report and open it in a new tab (printable). */
export async function openReport(path: string) {
  const html = await api<string>(path);
  const url = URL.createObjectURL(new Blob([html], { type: "text/html" }));
  window.open(url, "_blank", "noopener");
}

export function downloadJson(name: string, data: unknown) {
  const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }));
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  a.click();
  URL.revokeObjectURL(url);
}

// ---------------------------------------------------------------- types
export type Me = {
  id: number;
  email: string;
  role: "merchant" | "institution" | "reviewer";
  display_name: string;
  merchant?: { id: number; public_ref: string; display_name: string; sector: string; is_seasonal: boolean; simulated: boolean };
  institution?: { id: number; name: string; kind: string; simulated: boolean };
};

export type Subscore = { value: number | null; inputs: Record<string, unknown>; missing: string[]; explanation: string };
export type EvidenceBlock = {
  records: number;
  amount_millimes: number;
  weighted_evidence_confidence: number | null;
  count_weighted_confidence: number | null;
  verified_coverage_pct: number | null;
  verified_records: number;
};
export type MonthRow = {
  month: string;
  gross_revenue_millimes: number;
  refunds_millimes: number;
  delivery_fees_millimes: number;
  cash_receipts_millimes: number;
  operating_outflows_millimes: number;
  net_operating_cash_flow_millimes: number;
  documented_purchases_millimes: number;
  sales_coverage: "known" | "unknown";
  expenses_coverage: "known" | "unknown";
};
export type Analytics = {
  period: { from: string; to: string; as_of: string; months: number };
  monthly: MonthRow[];
  totals: Record<string, number>;
  evidence: {
    basis: string;
    income: EvidenceBlock;
    expenses: EvidenceBlock;
    overall: EvidenceBlock;
    source_breakdown: Record<string, { records: number; amount_millimes: number; share_pct: number | null }>;
  };
  obligations: {
    due_in_period: number;
    amount_due_millimes: number;
    paid_on_time_millimes: number;
    paid_late_millimes: number;
    unpaid_millimes: number;
    not_yet_due_count: number;
    outstanding_accepted_millimes: number;
    unresolved_references: string[];
  };
  score: {
    policy_version: string;
    status: string;
    score: number | null;
    reasons: string[];
    subscores: Record<"capacity" | "reliability" | "sustainability" | "continuity", Subscore>;
    weights: Record<string, number>;
    recommendation: string;
    disclaimer: string;
    open_flags: { total: number; material: number };
  };
  state_counts: Record<string, number>;
  seasonal_pattern?: { note: string; revenue_by_year_millimes: Record<string, number> };
};

export type ImportRow = {
  id: number;
  row_index: number;
  record_type: string;
  raw: Record<string, unknown>;
  normalized: Record<string, unknown>;
  errors: { field: string; code: string; message: string }[];
  warnings: { field: string; code: string; message: string }[];
  status: "valid" | "invalid" | "excluded";
  corrected_fields: string[];
};
export type ImportBatch = {
  id: number;
  source_kind: string;
  provider_id: string | null;
  status: string;
  extraction_provider: string | null;
  header: Record<string, any>; // eslint-disable-line @typescript-eslint/no-explicit-any
  summary: Record<string, any>; // eslint-disable-line @typescript-eslint/no-explicit-any
  simulated: boolean;
  duplicate_of_batch_id: number | null;
  created_at: string;
  rows?: ImportRow[];
  rows_total?: number;
};
export type EvidenceOut = {
  id: number;
  role: string | null;
  source_kind: string;
  tier_code: string;
  tier_label: string | null;
  base_confidence: number | null;
  adjusted_confidence: number | null;
  penalties: { code: string; points: number; reason: string }[];
  reasons: string[];
  independently_verified: boolean;
  verification_method: string;
  review_status: string;
  simulated: boolean;
};
export type EventOut = {
  id: number;
  kind: string;
  category: string;
  flow: string;
  amount_millimes: number;
  event_date: string;
  status: string;
  external_namespace: string;
  external_ref: string;
  canonical_state: string;
  confidence: number | null;
  independently_verified: boolean;
  simulated: boolean;
  description: string;
  best_source_kind: string | null;
  best_tier: string | null;
  evidence?: EvidenceOut[];
};
export type Flag = {
  id: number;
  merchant_id: number;
  rule_code: string;
  severity: string;
  status: string;
  explanation: string;
  details: Record<string, any>; // eslint-disable-line @typescript-eslint/no-explicit-any
  resolution: string | null;
  resolution_reason: string | null;
  created_at: string;
  events?: EventOut[];
  evidence?: EvidenceOut[];
};
export type SnapshotSummary = {
  id: number;
  version: number;
  period_from: string;
  period_to: string;
  policy_version: string;
  score_status: string;
  score: number | null;
  payload_sha256: string;
  generated_at: string;
};
export type Snapshot = SnapshotSummary & { payload: { analytics: Analytics } & Record<string, any> }; // eslint-disable-line @typescript-eslint/no-explicit-any
export type Grant = {
  id: number;
  institution_id: number;
  institution_name: string | null;
  snapshot_id: number;
  purpose: string;
  expires_at: string;
  revoked_at: string | null;
  state: "active" | "expired" | "revoked";
};
