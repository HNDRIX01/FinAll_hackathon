"use client";

// Review queue shared by the merchant (own flags, limited actions) and the operator reviewer
// (all merchants, all actions). Every decision needs a reason and is audited server-side.
// The allowed-action rules mirror backend/app/services/evidence/review.py; the backend enforces them.

import { useState } from "react";
import { api, type Flag } from "@/lib/api";
import { tnd } from "@/lib/format";
import { Badge, Button, Card, ConfidenceBadge, ErrorBox, Notice, SeverityBadge, StateBadge, inputCls, useApi } from "./ui";

const ALL_ACTIONS = ["keep_existing", "accept_incoming", "exclude", "accept", "dismiss"] as const;
const MERCHANT_ACTIONS = new Set(["keep_existing", "exclude", "dismiss"]);
const DISMISSABLE = new Set(["DUPLICATE_DOCUMENT", "REVENUE_SPIKE", "SPLIT_NATIVE_TRANSACTIONS", "DUPLICATE_EXTERNAL_REFERENCE", "INVALID_DATE", "INCONSISTENT_MERCHANT_IDENTITY"]);
const CONFLICT_RULES = new Set(["CONFLICTING_AMOUNTS", "IMPOSSIBLE_STATUS_TRANSITION"]);

const ACTION_LABELS: Record<string, string> = {
  keep_existing: "Keep existing source (reject incoming)",
  accept_incoming: "Accept incoming values",
  exclude: "Exclude the record from indicators",
  accept: "Accept the record as valid",
  dismiss: "Dismiss (informational flag)",
};

export function allowedActions(flag: Flag, role: "merchant" | "reviewer"): string[] {
  return ALL_ACTIONS.filter((a) => {
    if (role === "merchant" && !MERCHANT_ACTIONS.has(a)) return false;
    if (a === "dismiss" && !DISMISSABLE.has(flag.rule_code)) return false;
    if ((a === "keep_existing" || a === "accept_incoming") && !CONFLICT_RULES.has(flag.rule_code)) return false;
    return true;
  });
}

type Side = { amount_millimes?: number; event_date?: string; status?: string; source_kind?: string | null; confidence?: number | null; reference?: string };

function SideBySide({ details }: { details: Flag["details"] }) {
  const sbs = details?.side_by_side as { existing?: Side; incoming?: Side } | undefined;
  if (!sbs) return null;
  const rows: [string, (s?: Side) => string][] = [
    ["Amount", (s) => tnd(s?.amount_millimes ?? null)],
    ["Date", (s) => s?.event_date ?? "—"],
    ["Status", (s) => s?.status ?? "—"],
    ["Source", (s) => s?.source_kind ?? "—"],
    ["Source confidence", (s) => (s?.confidence === null || s?.confidence === undefined ? "—" : `${s.confidence}%`)],
  ];
  return (
    <table className="mt-2 w-full max-w-xl text-xs">
      <thead className="text-left text-slate-500"><tr><th /><th>Existing (accepted)</th><th>Incoming (quarantined)</th></tr></thead>
      <tbody>
        {rows.map(([label, f]) => {
          const a = f(sbs.existing);
          const b = f(sbs.incoming);
          return (
            <tr key={label} className="border-t border-slate-100">
              <td className="py-0.5 text-slate-500">{label}</td>
              <td>{a}</td>
              <td className={a !== b ? "font-semibold text-red-800" : ""}>{b}{a !== b ? " ≠" : ""}</td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}

function FlagCard({ flag, role, onResolved }: { flag: Flag; role: "merchant" | "reviewer"; onResolved: () => void }) {
  const actions = allowedActions(flag, role);
  const [action, setAction] = useState(actions[0] ?? "");
  const [reason, setReason] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function resolve() {
    setBusy(true);
    setError(null);
    try {
      await api(`/reviews/${flag.id}/resolve`, { method: "POST", json: { action, reason } });
      onResolved();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  const otherDetails = Object.entries(flag.details ?? {}).filter(([k]) => k !== "side_by_side");
  return (
    <li className="rounded border border-slate-200 p-3">
      <div className="flex flex-wrap items-center gap-2">
        <SeverityBadge severity={flag.severity} />
        <span className="font-mono text-xs font-semibold">{flag.rule_code}</span>
        <Badge tone={flag.status === "open" ? "amber" : "green"}>{flag.status}</Badge>
        {role === "reviewer" && <Badge>merchant #{flag.merchant_id}</Badge>}
        <span className="ml-auto text-xs text-slate-500">flag #{flag.id}</span>
      </div>
      <p className="mt-1 text-sm text-slate-800">{flag.explanation}</p>
      <SideBySide details={flag.details} />
      {otherDetails.length > 0 && (
        <details className="mt-1 text-xs"><summary className="cursor-pointer text-slate-600">Rule details</summary>
          <pre className="overflow-x-auto whitespace-pre-wrap bg-slate-50 p-1">{JSON.stringify(Object.fromEntries(otherDetails), null, 1)}</pre>
        </details>
      )}
      {(flag.events ?? []).length > 0 && (
        <ul className="mt-2 text-xs">
          {(flag.events ?? []).map((e) => (
            <li key={e.id} className="flex flex-wrap items-center gap-2">
              <StateBadge state={e.canonical_state} />
              <span>{e.event_date} · {e.kind}/{e.category} · {tnd(e.amount_millimes)} · {e.external_ref}</span>
            </li>
          ))}
        </ul>
      )}
      {(flag.evidence ?? []).length > 0 && (
        <div className="mt-1 flex flex-wrap gap-2 text-xs">
          {(flag.evidence ?? []).map((ev) => (
            <span key={ev.id} className="inline-flex items-center gap-1">evidence #{ev.id} {ev.source_kind}<ConfidenceBadge value={ev.adjusted_confidence} /></span>
          ))}
        </div>
      )}
      {flag.status === "open" ? (
        actions.length > 0 ? (
          <div className="mt-2 flex flex-wrap items-end gap-2">
            <select className={inputCls} value={action} onChange={(e) => setAction(e.target.value)} aria-label="Decision">
              {actions.map((a) => <option key={a} value={a}>{ACTION_LABELS[a]}</option>)}
            </select>
            <input className={`${inputCls} w-72`} placeholder="Reason (required, audited)" value={reason} onChange={(e) => setReason(e.target.value)} />
            <Button disabled={busy || reason.trim().length < 3} onClick={resolve}>Resolve</Button>
          </div>
        ) : (
          <p className="mt-2 text-xs text-amber-900">This decision requires an authorized reviewer.</p>
        )
      ) : (
        <p className="mt-2 text-xs text-slate-600">Resolution: {flag.resolution} — {flag.resolution_reason}</p>
      )}
      {role === "merchant" && flag.status === "open" && CONFLICT_RULES.has(flag.rule_code) && (
        <p className="mt-1 text-xs text-slate-500">Accepting the incoming values of a conflict needs a reviewer, so a merchant cannot raise their own figures.</p>
      )}
      <ErrorBox error={error} />
    </li>
  );
}

export function ReviewQueue({ role }: { role: "merchant" | "reviewer" }) {
  const [status, setStatus] = useState("open");
  const [merchantId, setMerchantId] = useState("");
  const path = `/reviews?status=${status}${role === "reviewer" && merchantId ? `&merchant_id=${merchantId}` : ""}`;
  const { data, error, loading, reload } = useApi<Flag[]>(path);
  return (
    <Card title={role === "reviewer" ? "Cross-merchant review queue" : "My review queue"}>
      <div className="mb-3 flex flex-wrap items-end gap-3 text-sm">
        <label className="flex flex-col gap-1">Status
          <select className={inputCls} value={status} onChange={(e) => setStatus(e.target.value)}>
            {["open", "resolved", "dismissed", "all"].map((s) => <option key={s}>{s}</option>)}
          </select>
        </label>
        {role === "reviewer" && (
          <label className="flex flex-col gap-1">Merchant id
            <input className={`${inputCls} w-24`} value={merchantId} onChange={(e) => setMerchantId(e.target.value.replace(/\D/g, ""))} placeholder="all" />
          </label>
        )}
        <Button variant="secondary" onClick={reload}>Refresh</Button>
      </div>
      <Notice tone="gray">Open high or blocking flags keep the score partial; conflicting records stay quarantined and excluded until a decision is made.</Notice>
      <ErrorBox error={error} />
      {loading && <p className="mt-2 text-sm text-slate-500">Loading…</p>}
      <ul className="mt-3 flex flex-col gap-3">
        {(data ?? []).map((f) => <FlagCard key={f.id} flag={f} role={role} onResolved={reload} />)}
      </ul>
      {data?.length === 0 && <p className="mt-2 text-sm text-slate-500">No {status === "all" ? "" : status} flags.</p>}
    </Card>
  );
}
