"use client";

// Authorized analyst workspace: the complete Phase 1 dashboard, opened only through a purpose-bound,
// time-limited access case for one named applicant. Read-only; every view is audited server-side.

import { useState } from "react";
import { AnalyticsView } from "@/components/Assessment";
import { Shell } from "@/components/Shell";
import { Badge, Button, Card, ErrorBox, Field, Notice, SeverityBadge, StateBadge, inputCls, useApi } from "@/components/ui";
import { api, type Analytics, type AnalystCase, type EventOut, type Flag, type Grant, type ImportBatch, type SnapshotSummary } from "@/lib/api";
import { tnd } from "@/lib/format";

type Dashboard = {
  case: AnalystCase; analytics: Analytics; review_flags: Flag[]; imports: ImportBatch[];
  coverage: { coverage: { scope: string; level: string; source_label: string; date_from: string; date_to: string; completeness: string }[] };
  snapshots: SnapshotSummary[]; grants: Grant[];
  access_requests: { id: number; status: string; purpose: string; institution: { name: string } }[];
  audit_trail: { id: number; action: string; entity_type: string; entity_id: string; actor_user_id: number | null; created_at: string }[];
  notice: string;
};

function OpenCase({ onOpened }: { onOpened: () => void }) {
  const purposes = useApi<{ purposes: { code: string; label: string }[]; max_hours: number }>("/analyst/purposes");
  const [ref, setRef] = useState("MRC-A-1001");
  const [purpose, setPurpose] = useState("user_support_request");
  const [why, setWhy] = useState("");
  const [hours, setHours] = useState("2");
  const [error, setError] = useState<string | null>(null);
  async function open() {
    setError(null);
    try {
      await api("/analyst/cases", { method: "POST", json: { merchant_ref: ref, purpose_code: purpose, justification: why, hours: Number(hours) } });
      setWhy("");
      onOpened();
    } catch (e) { setError((e as Error).message); }
  }
  return (
    <Card title="Open an access case">
      <div className="flex flex-col gap-2">
        <Field label="Applicant reference"><input className={`${inputCls} font-mono`} value={ref} onChange={(e) => setRef(e.target.value)} /></Field>
        <Field label="Purpose">
          <select className={inputCls} value={purpose} onChange={(e) => setPurpose(e.target.value)}>
            {(purposes.data?.purposes ?? []).map((p) => <option key={p.code} value={p.code}>{p.label}</option>)}
          </select>
        </Field>
        <Field label="Justification" hint="e.g. support ticket or review item reference"><input className={inputCls} value={why} onChange={(e) => setWhy(e.target.value)} /></Field>
        <Field label={`Duration (hours, max ${purposes.data?.max_hours ?? 8})`}><input className={`${inputCls} w-20`} value={hours} onChange={(e) => setHours(e.target.value.replace(/\D/g, ""))} /></Field>
        <ErrorBox error={error ?? purposes.error} />
        <Button disabled={why.trim().length < 10 || !Number(hours)} onClick={open}>Open case</Button>
      </div>
    </Card>
  );
}

function Drilldown({ caseId }: { caseId: number }) {
  const [state, setState] = useState("");
  const [kind, setKind] = useState("");
  const q = new URLSearchParams({ limit: "100", ...(state ? { state } : {}), ...(kind ? { kind } : {}) });
  const tx = useApi<{ total: number; items: EventOut[] }>(`/analyst/cases/${caseId}/transactions?${q}`);
  return (
    <Card title={`Record drill-down (${tx.data?.total ?? "…"})`}>
      <div className="mb-2 flex flex-wrap gap-2">
        <select aria-label="State filter" className={inputCls} value={state} onChange={(e) => setState(e.target.value)}>
          <option value="">all states</option>{["accepted", "quarantined", "pending_review", "duplicate", "rejected"].map((s) => <option key={s}>{s}</option>)}
        </select>
        <select aria-label="Kind filter" className={inputCls} value={kind} onChange={(e) => setKind(e.target.value)}>
          <option value="">all kinds</option>{["sale", "payment", "transfer", "refund", "fee", "purchase_invoice", "settlement"].map((s) => <option key={s}>{s}</option>)}
        </select>
      </div>
      <ErrorBox error={tx.error} />
      <div className="max-h-96 overflow-auto">
        <table className="w-full text-xs">
          <thead className="text-left text-slate-500"><tr><th>Date</th><th>Kind / category</th><th>Amount</th><th>State</th><th>Source</th><th>Conf.</th><th>Namespace</th></tr></thead>
          <tbody>
            {(tx.data?.items ?? []).map((e) => (
              <tr key={e.id} className="border-t border-slate-100">
                <td>{e.event_date}</td><td>{e.kind} / {e.category}</td><td>{tnd(e.amount_millimes)}</td>
                <td><StateBadge state={e.canonical_state} /></td><td>{e.best_tier ?? "—"}</td><td>{e.confidence ?? "—"}</td>
                <td className="font-mono">{e.external_namespace}{e.simulated ? " (sim.)" : ""}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Card>
  );
}

function CaseView({ id, onClosed }: { id: number; onClosed: () => void }) {
  const d = useApi<Dashboard>(`/analyst/cases/${id}/dashboard`);
  if (d.error) return <ErrorBox error={d.error} />;
  if (!d.data) return <p className="text-sm text-slate-500">Loading authorized view…</p>;
  const x = d.data;
  return (
    <div className="flex flex-col gap-4">
      <Card title={`${x.case.display_name} (${x.case.merchant_ref})`}
        actions={<Button variant="secondary" onClick={async () => { await api(`/analyst/cases/${id}/close`, { method: "POST" }); onClosed(); }}>Close case</Button>}>
        <Notice tone="violet">{x.notice} Purpose: {x.case.purpose_label}. Expires {x.case.expires_at.replace("T", " ").slice(0, 16)} UTC.</Notice>
      </Card>
      <AnalyticsView a={x.analytics} />
      <div className="grid gap-4 lg:grid-cols-2">
        <Card title={`Review flags (${x.review_flags.length})`}>
          <ul className="flex max-h-72 flex-col gap-1 overflow-auto text-sm">
            {x.review_flags.map((f) => (
              <li key={f.id} className="flex flex-wrap items-center gap-2"><SeverityBadge severity={f.severity} /><span className="font-mono text-xs">{f.rule_code}</span>
                <Badge tone={f.status === "open" ? "amber" : "gray"}>{f.status}</Badge><span className="text-xs text-slate-600">{f.explanation}</span></li>
            ))}
            {x.review_flags.length === 0 && <li className="text-slate-500">None</li>}
          </ul>
        </Card>
        <Card title={`Imports & provenance (${x.imports.length})`}>
          <ul className="flex max-h-72 flex-col gap-1 overflow-auto text-xs">
            {x.imports.map((b) => <li key={b.id}>#{b.id} · {b.source_kind}{b.provider_id ? ` (${b.provider_id})` : ""} · <Badge>{b.status}</Badge> · {b.created_at.slice(0, 10)}{b.simulated ? " · simulated" : ""}</li>)}
          </ul>
          <h3 className="mt-3 text-sm font-medium">Coverage declarations</h3>
          <ul className="text-xs">{x.coverage.coverage.map((c, i) => <li key={i}>{c.scope} · {c.level} · {c.date_from} → {c.date_to} · {c.completeness}</li>)}</ul>
        </Card>
        <Card title="Snapshots, grants and partner requests">
          <ul className="text-xs">{x.snapshots.map((s) => <li key={s.id}>v{s.version} · {s.score_status} · score {s.score ?? "—"} · <span className="font-mono">{s.payload_sha256.slice(0, 12)}…</span></li>)}</ul>
          <ul className="mt-2 text-xs">{x.grants.map((g) => <li key={g.id}>Grant #{g.id} → {g.institution_name} · {g.state} · until {g.expires_at.slice(0, 10)}</li>)}</ul>
          <ul className="mt-2 text-xs">{x.access_requests.map((r) => <li key={r.id}>Request #{r.id} · {r.institution.name} · {r.status} · {r.purpose}</li>)}</ul>
        </Card>
        <Card title="Audit trail (latest)">
          <ul className="max-h-72 overflow-auto font-mono text-xs">
            {x.audit_trail.map((a) => <li key={a.id}>{a.created_at.replace("T", " ").slice(0, 19)} · {a.action} · {a.entity_type}#{a.entity_id}{a.actor_user_id ? ` · user ${a.actor_user_id}` : ""}</li>)}
          </ul>
        </Card>
      </div>
      <Drilldown caseId={id} />
    </div>
  );
}

function Workspace() {
  const cases = useApi<AnalystCase[]>("/analyst/cases");
  const [selected, setSelected] = useState<number | null>(null);
  return (
    <div className="flex flex-col gap-4">
      <Notice tone="gray">The analyst role alone opens nothing. Each applicant view needs an active case with a declared purpose (max 8 hours). Scores cannot be edited and verification cannot be bypassed. Sponsors and campaign managers have no access here.</Notice>
      <div className="grid gap-4 lg:grid-cols-2">
        <OpenCase onOpened={cases.reload} />
        <Card title="My access cases">
          <ErrorBox error={cases.error} />
          <ul className="flex flex-col gap-1 text-sm">
            {(cases.data ?? []).map((c) => (
              <li key={c.id} className="flex flex-wrap items-center justify-between gap-2">
                <span>#{c.id} · {c.merchant_ref} · {c.purpose_code.replaceAll("_", " ")}</span>
                <span className="flex items-center gap-2">
                  <Badge tone={c.state === "active" ? "green" : "gray"}>{c.state}</Badge>
                  {c.state === "active" && <Button variant="secondary" onClick={() => setSelected(c.id)}>Open dashboard</Button>}
                </span>
              </li>
            ))}
            {cases.data?.length === 0 && <li className="text-slate-500">No cases yet.</li>}
          </ul>
        </Card>
      </div>
      {selected && <CaseView key={selected} id={selected} onClosed={() => { setSelected(null); cases.reload(); }} />}
    </div>
  );
}

export default function AnalystPage() {
  return <Shell role="analyst" active="/analyst" title="Analyst workspace" intro="Open a purpose-bound case to see one applicant's detailed assessment. Every access is recorded.">{() => <Workspace />}</Shell>;
}
