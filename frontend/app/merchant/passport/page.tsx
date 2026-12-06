"use client";

import { useState } from "react";
import { AnalyticsView } from "@/components/Assessment";
import { Shell } from "@/components/Shell";
import { Badge, Button, Card, ErrorBox, Field, Notice, inputCls, useApi } from "@/components/ui";
import { api, downloadJson, openReport, type Grant, type Snapshot, type SnapshotSummary } from "@/lib/api";
import { STATUS_LABELS } from "@/lib/format";

type Institution = { id: number; name: string; kind: string; simulated: boolean; verified: boolean };
const SCOPES = [
  { item: "score", label: "Complementary score with its explanation" },
  { item: "evidence_confidence", label: "Evidence reliability and verified coverage" },
  { item: "history_summary", label: "Monthly income and expense history" },
  { item: "obligations", label: "Bills and supplier obligations (totals only)" },
];

function ShareForm({ snapshot, onShared }: { snapshot: SnapshotSummary; onShared: () => void }) {
  const insts = useApi<Institution[]>("/institutions");
  const [institution, setInstitution] = useState("");
  const [purpose, setPurpose] = useState("Working-capital financing application");
  const [days, setDays] = useState("30");
  const [scope, setScope] = useState<string[]>(SCOPES.map((s) => s.item));
  const [error, setError] = useState<string | null>(null);
  async function share() {
    setError(null);
    try {
      await api(`/assessments/${snapshot.id}/shares`, { method: "POST", json: { institution_id: Number(institution), purpose, expires_in_days: Number(days), scope_items: scope } });
      onShared();
    } catch (e) {
      setError((e as Error).message);
    }
  }
  return (
    <div className="flex flex-col gap-2">
      <div className="flex flex-wrap items-end gap-2">
        <Field label="Institution">
          <select className={inputCls} value={institution} onChange={(e) => setInstitution(e.target.value)}>
            <option value="">choose…</option>
            {(insts.data ?? []).map((i) => <option key={i.id} value={i.id} disabled={!i.verified}>{i.name} ({i.kind}{i.simulated ? ", synthetic" : ""}{i.verified ? "" : ", not verified"})</option>)}
          </select>
        </Field>
        <Field label="Purpose"><input className={`${inputCls} w-64`} value={purpose} onChange={(e) => setPurpose(e.target.value)} /></Field>
        <Field label="Expires in (days, max 180)"><input className={`${inputCls} w-20`} value={days} onChange={(e) => setDays(e.target.value.replace(/\D/g, ""))} /></Field>
        <Button disabled={!institution || purpose.trim().length < 3 || !days || scope.length === 0} onClick={share}>Share snapshot v{snapshot.version}</Button>
      </div>
      <fieldset className="flex flex-wrap gap-3 text-sm">
        <legend className="text-xs text-slate-600">What the partner may see</legend>
        {SCOPES.map((s) => (
          <label key={s.item} className="flex items-center gap-1">
            <input type="checkbox" checked={scope.includes(s.item)} onChange={(e) => setScope(e.target.checked ? [...scope, s.item] : scope.filter((x) => x !== s.item))} />
            {s.label}
          </label>
        ))}
      </fieldset>
      <p className="text-xs text-slate-500">Only the ticked parts of this immutable snapshot are shared, for this purpose, until expiry or revocation. Original documents and internal review details are never shared. Revoking stops future access but cannot recall copies already downloaded.</p>
      <ErrorBox error={error ?? insts.error} />
    </div>
  );
}

function Passport() {
  const snaps = useApi<SnapshotSummary[]>("/assessments");
  const grants = useApi<Grant[]>("/shares");
  const [selected, setSelected] = useState<Snapshot | null>(null);
  const [period, setPeriod] = useState({ from: "", to: "" });
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function run(fn: () => Promise<void>) {
    setBusy(true);
    setError(null);
    try { await fn(); } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  }
  const generate = () => run(async () => {
    if ((period.from && !period.to) || (!period.from && period.to)) throw new Error("Set both period dates, or leave both empty for the default window");
    const s = await api<Snapshot>("/assessments", {
      method: "POST", json: period.from && period.to ? { period_from: period.from, period_to: period.to } : {},
    });
    setSelected(s);
    snaps.reload();
  });
  const open = (id: number) => run(async () => setSelected(await api<Snapshot>(`/assessments/${id}`)));

  return (
    <div className="flex flex-col gap-4">
      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="Financial passport snapshots" actions={<Button disabled={busy} onClick={generate}>Generate snapshot</Button>}>
          <p className="text-xs text-slate-600">A snapshot freezes the indicators, evidence summary, open flags and limitations for the chosen period (default: the last 12 complete calendar months). It is immutable and fingerprinted (SHA-256); a new assessment creates a new version.</p>
          <div className="mt-2 flex flex-wrap items-end gap-2">
            <Field label="Period from (optional)"><input type="date" className={inputCls} value={period.from} onChange={(e) => setPeriod({ ...period, from: e.target.value })} /></Field>
            <Field label="to"><input type="date" className={inputCls} value={period.to} onChange={(e) => setPeriod({ ...period, to: e.target.value })} /></Field>
          </div>
          <ul className="mt-3 flex flex-col gap-1 text-sm">
            {(snaps.data ?? []).map((s) => (
              <li key={s.id} className={`flex flex-wrap items-center gap-2 rounded p-1 ${selected?.id === s.id ? "bg-blue-50" : ""}`}>
                <button className="inline-flex min-h-6 min-w-6 items-center justify-center px-1 font-semibold text-blue-700 underline" onClick={() => open(s.id)}>v{s.version}</button>
                <span>{s.period_from} → {s.period_to}</span>
                <Badge tone={s.score_status === "complete" ? "green" : "amber"}>{STATUS_LABELS[s.score_status] ?? s.score_status}</Badge>
                <span>score {s.score ?? "—"}</span>
                <span className="font-mono text-xs text-slate-500" title={s.payload_sha256}>{s.payload_sha256.slice(0, 12)}…</span>
              </li>
            ))}
            {snaps.data?.length === 0 && <li className="text-slate-500">No snapshot yet.</li>}
          </ul>
          <ErrorBox error={error ?? snaps.error} />
        </Card>
        <Card title="Sharing grants">
          {selected ? <ShareForm key={selected.id} snapshot={selected} onShared={grants.reload} /> : <p className="text-sm text-slate-500">Open or generate a snapshot to share it.</p>}
          <ul className="mt-3 flex flex-col gap-1 text-sm">
            {(grants.data ?? []).map((g) => (
              <li key={g.id} className="flex flex-wrap items-center gap-2">
                <span>#{g.id}</span>
                <span className="font-medium">{g.institution_name}</span>
                <span>snapshot {g.snapshot_id}</span>
                <span className="text-xs text-slate-500">“{g.purpose}” · expires {g.expires_at.slice(0, 10)}</span>
                <Badge tone={g.state === "active" ? "green" : "gray"}>{g.state}</Badge>
                {g.state === "active" && (
                  <Button variant="danger" disabled={busy} onClick={() => run(async () => { await api(`/shares/${g.id}`, { method: "DELETE" }); grants.reload(); })}>Revoke</Button>
                )}
              </li>
            ))}
            {grants.data?.length === 0 && <li className="text-slate-500">Not shared with anyone.</li>}
          </ul>
          <ErrorBox error={grants.error} />
        </Card>
      </div>
      {selected && (
        <Card title={`Snapshot v${selected.version} · ${selected.payload.merchant?.display_name ?? ""}`}
          actions={
            <div className="flex gap-2">
              <Button variant="secondary" onClick={() => run(() => openReport(`/assessments/${selected.id}/report.html`))}>Printable report</Button>
              <Button variant="secondary" onClick={() => downloadJson(`passport-v${selected.version}.json`, selected.payload)}>Download JSON</Button>
            </div>
          }>
          <p className="font-mono text-xs text-slate-500">SHA-256 {selected.payload_sha256} · generated {selected.generated_at}</p>
          {selected.payload.labels?.contains_simulated_data && <Notice tone="amber">{selected.payload.labels.simulated_sources}</Notice>}
          <div className="mt-3"><AnalyticsView a={selected.payload.analytics} /></div>
          <div className="mt-4 grid gap-4 lg:grid-cols-2">
            <Card title="Open review flags at snapshot time">
              <ul className="text-sm">
                {(selected.payload.review_status?.open_flags ?? []).map((f: { id: number; rule_code: string; severity: string; explanation: string }) => <li key={f.id}>{f.rule_code} ({f.severity}): {f.explanation}</li>)}
                {(selected.payload.review_status?.open_flags ?? []).length === 0 && <li className="text-slate-500">None</li>}
              </ul>
            </Card>
            <Card title="Limitations">
              <ul className="list-disc pl-5 text-sm">{(selected.payload.limitations ?? []).map((l: string) => <li key={l}>{l}</li>)}</ul>
            </Card>
          </div>
        </Card>
      )}
    </div>
  );
}

export default function PassportPage() {
  return <Shell role="merchant" active="/merchant/progress" title="Snapshots and sharing" intro="Save a dated copy of your report and choose which partner can see it.">{() => <Passport />}</Shell>;
}
