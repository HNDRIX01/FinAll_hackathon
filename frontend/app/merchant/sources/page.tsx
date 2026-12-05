"use client";

import { useState } from "react";
import { ImportReview } from "@/components/ImportReview";
import { Shell } from "@/components/Shell";
import { Badge, Button, Card, ErrorBox, Field, Notice, inputCls, useApi } from "@/components/ui";
import { api, uploadFile, type ImportBatch } from "@/lib/api";

type Partner = { id: string; kind: string; display_name: string; connector_available: boolean; linked_account: boolean; label: string; description: string };
type Consent = { id: number; partner_id: string; scope: string; purpose: string; date_from: string; date_to: string; expires_at: string; state: string };

const DEMO_FROM = "2024-12-01";
const DEMO_TO = "2026-11-30";

function Connectors({ onBatch }: { onBatch: (id: number) => void }) {
  const partners = useApi<Partner[]>("/partners");
  const consents = useApi<Consent[]>("/consents");
  const [form, setForm] = useState({ from: DEMO_FROM, to: DEMO_TO, purpose: "Reconstruct my commercial history for a financial passport" });
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function run(fn: () => Promise<void>) {
    setBusy(true);
    setError(null);
    try { await fn(); } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  }
  const consentFor = (p: Partner) => (consents.data ?? []).find((c) => c.partner_id === p.id && c.state === "active");

  return (
    <Card title="Partner connectors (simulated Python adapters)">
      <Notice tone="amber">Mock courier and supplier adapters backed by synthetic datasets. No real partner API is called; retrieval requires your scoped consent and uses the account reference held by the server.</Notice>
      <div className="mt-3 flex flex-wrap items-end gap-3">
        <Field label="Consent from"><input type="date" className={inputCls} value={form.from} onChange={(e) => setForm({ ...form, from: e.target.value })} /></Field>
        <Field label="to"><input type="date" className={inputCls} value={form.to} onChange={(e) => setForm({ ...form, to: e.target.value })} /></Field>
        <Field label="Purpose"><input className={`${inputCls} w-80`} value={form.purpose} onChange={(e) => setForm({ ...form, purpose: e.target.value })} /></Field>
      </div>
      <ul className="mt-3 flex flex-col gap-2">
        {(partners.data ?? []).map((p) => {
          const c = consentFor(p);
          return (
            <li key={p.id} className="flex flex-wrap items-center gap-2 rounded border border-slate-200 p-2 text-sm">
              <span className="font-medium">{p.display_name}</span>
              <Badge tone="amber">{p.label}</Badge>
              {!p.connector_available && <Badge>export upload only</Badge>}
              {p.connector_available && !p.linked_account && <Badge tone="red">no linked account</Badge>}
              <span className="ml-auto flex gap-2">
                {p.connector_available && p.linked_account && !c && (
                  <Button variant="secondary" disabled={busy} onClick={() => run(async () => {
                    await api("/consents", { method: "POST", json: { partner_id: p.id, scope: p.kind === "delivery" ? "delivery_history" : "supplier_invoices", purpose: form.purpose, date_from: form.from, date_to: form.to } });
                    consents.reload();
                  })}>Grant consent</Button>
                )}
                {c && (
                  <>
                    <span className="text-xs text-slate-500">consent #{c.id} {c.date_from}→{c.date_to}</span>
                    <Button disabled={busy} onClick={() => run(async () => {
                      const b = await api<ImportBatch>("/imports/partners", { method: "POST", json: { partner_id: p.id, consent_id: c.id, date_from: c.date_from, date_to: c.date_to } });
                      onBatch(b.id);
                    })}>Retrieve &amp; preview</Button>
                    <Button variant="danger" disabled={busy} onClick={() => run(async () => { await api(`/consents/${c.id}`, { method: "DELETE" }); consents.reload(); })}>Revoke</Button>
                  </>
                )}
              </span>
            </li>
          );
        })}
      </ul>
      <ErrorBox error={error ?? partners.error ?? consents.error} />
    </Card>
  );
}

function Upload({ onBatch }: { onBatch: (id: number) => void }) {
  const [file, setFile] = useState<File | null>(null);
  const [kind, setKind] = useState("document");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  async function go() {
    if (!file) return;
    setBusy(true);
    setError(null);
    try {
      const b = await uploadFile(file, kind);
      onBatch(b.id);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <Card title="Upload evidence (CSV/XLSX exports, scanned PDF/images)">
      <div className="flex flex-wrap items-end gap-3">
        <Field label="Source kind">
          <select className={inputCls} value={kind} onChange={(e) => setKind(e.target.value)}>
            <option value="document">Scanned document (invoice, receipt, handwritten ledger) — AI extraction</option>
            <option value="delivery_export">Courier COD export (CSV/XLSX) — deterministic parser</option>
            <option value="supplier_export">Supplier invoice export (CSV/XLSX) — deterministic parser</option>
          </select>
        </Field>
        <Field label="File" hint="PDF, PNG, JPEG, CSV, XLSX · max 10 MB · synthetic data only">
          <input type="file" accept=".pdf,.png,.jpg,.jpeg,.csv,.xlsx" className="text-sm"
            onChange={(e) => {
              const f = e.target.files?.[0] ?? null;
              setFile(f);
              setError(null);
              // Scans and photos can only be read by the document extractor.
              if (f && /\.(pdf|png|jpe?g)$/i.test(f.name)) setKind("document");
            }} />
        </Field>
        <div className="flex flex-col gap-1">
          <Button disabled={!file || busy} onClick={go}>{busy ? "Uploading & extracting…" : "Upload & preview"}</Button>
          {!file && <span className="text-xs text-slate-500">Choose a file first</span>}
        </div>
      </div>
      {file && /\.(csv|xlsx)$/i.test(file.name) && kind === "document" && (
        <p className="mt-2 text-xs text-amber-800">Spreadsheets are read by the deterministic parser: set the source kind to the courier or supplier export.</p>
      )}
      <p className="mt-2 text-xs text-slate-500">Demo files are in <code>backend/fixtures/uploads/</code>. Originals are stored privately with their SHA-256; identical re-uploads are detected and never counted twice.</p>
      <ErrorBox error={error} />
    </Card>
  );
}

type CoverageOut = {
  expenses_complete_reviewed: boolean; obligations_complete_reviewed: boolean; note: string | null;
  coverage: { scope: string; level: string; source_label: string; date_from: string; date_to: string; completeness: string }[];
  recurring_obligations: { label: string; category: string; monthly_amount_millimes: number; start_date: string; end_date: string | null; included_in_recorded_outflows: boolean }[];
};

function Completeness() {
  const cov = useApi<CoverageOut>("/profile/coverage");
  const [from, setFrom] = useState(DEMO_FROM);
  const [to, setTo] = useState(DEMO_TO);
  const [flags, setFlags] = useState({ sales: true, expenses: true, obligations: true, expRev: true, oblRev: true });
  const [rec, setRec] = useState([
    { label: "Storage room rent (paid cash, not in records)", category: "rent", monthly_tnd: "350", start_date: "2024-12-01", end_date: "", included: false },
    { label: "Existing microloan installment", category: "loan_installment", monthly_tnd: "120", start_date: "2025-06-01", end_date: "2027-05-31", included: false },
  ]);
  const [note, setNote] = useState("Courier, app payments and the weekly market are my only sales channels (synthetic declaration)");
  const [msg, setMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function save() {
    setError(null);
    try {
      const scope = (complete: boolean) => ({ date_from: from, date_to: to, complete });
      await api("/profile/coverage", {
        method: "PUT", json: {
          sales: scope(flags.sales), expenses: scope(flags.expenses), obligations: scope(flags.obligations),
          expenses_complete_reviewed: flags.expRev, obligations_complete_reviewed: flags.oblRev, note,
          recurring_obligations: rec.filter((r) => r.label && Number(r.monthly_tnd) > 0).map((r) => ({
            label: r.label, category: r.category, monthly_amount_millimes: Math.round(Number(r.monthly_tnd) * 1000),
            start_date: r.start_date, end_date: r.end_date || null, included_in_recorded_outflows: r.included })),
        },
      });
      setMsg("Completeness review saved.");
      cov.reload();
    } catch (e) {
      setError((e as Error).message);
    }
  }
  return (
    <Card title="Completeness review & known obligations">
      <p className="text-xs text-slate-600">Missing data is unknown, not zero. Declare which periods your sources cover completely and list recurring obligations that are not already in your records (to avoid counting them twice). This is a self-declaration shown to institutions as such.</p>
      <div className="mt-2 flex flex-wrap items-end gap-3 text-sm">
        <Field label="Covered from"><input type="date" className={inputCls} value={from} onChange={(e) => setFrom(e.target.value)} /></Field>
        <Field label="to"><input type="date" className={inputCls} value={to} onChange={(e) => setTo(e.target.value)} /></Field>
        {(["sales", "expenses", "obligations"] as const).map((k) => (
          <label key={k} className="flex items-center gap-1"><input type="checkbox" checked={flags[k]} onChange={(e) => setFlags({ ...flags, [k]: e.target.checked })} /> {k} complete</label>
        ))}
        <label className="flex items-center gap-1"><input type="checkbox" checked={flags.expRev} onChange={(e) => setFlags({ ...flags, expRev: e.target.checked })} /> operating expenses reviewed complete</label>
        <label className="flex items-center gap-1"><input type="checkbox" checked={flags.oblRev} onChange={(e) => setFlags({ ...flags, oblRev: e.target.checked })} /> known obligations declared complete</label>
      </div>
      <table className="mt-3 w-full text-xs">
        <thead className="text-left text-slate-500"><tr><th>Recurring obligation</th><th>Category</th><th>TND / month</th><th>Start</th><th>End</th><th>Already in records?</th><th /></tr></thead>
        <tbody>
          {rec.map((r, i) => (
            <tr key={i}>
              <td><input className={`${inputCls} w-64`} value={r.label} onChange={(e) => setRec(rec.map((x, j) => j === i ? { ...x, label: e.target.value } : x))} /></td>
              <td><select className={inputCls} value={r.category} onChange={(e) => setRec(rec.map((x, j) => j === i ? { ...x, category: e.target.value } : x))}>
                {["rent", "loan_installment", "household", "utilities", "other"].map((c) => <option key={c}>{c}</option>)}</select></td>
              <td><input className={`${inputCls} w-20`} value={r.monthly_tnd} onChange={(e) => setRec(rec.map((x, j) => j === i ? { ...x, monthly_tnd: e.target.value } : x))} /></td>
              <td><input type="date" className={inputCls} value={r.start_date} onChange={(e) => setRec(rec.map((x, j) => j === i ? { ...x, start_date: e.target.value } : x))} /></td>
              <td><input type="date" className={inputCls} value={r.end_date} onChange={(e) => setRec(rec.map((x, j) => j === i ? { ...x, end_date: e.target.value } : x))} /></td>
              <td><input type="checkbox" checked={r.included} onChange={(e) => setRec(rec.map((x, j) => j === i ? { ...x, included: e.target.checked } : x))} /></td>
              <td><button className="text-red-700 underline" onClick={() => setRec(rec.filter((_, j) => j !== i))}>remove</button></td>
            </tr>
          ))}
        </tbody>
      </table>
      <button className="mt-1 text-xs text-blue-700 underline" onClick={() => setRec([...rec, { label: "", category: "other", monthly_tnd: "", start_date: DEMO_FROM, end_date: "", included: false }])}>+ add obligation</button>
      <div className="mt-2"><Field label="Note"><input className={`${inputCls} w-full`} value={note} onChange={(e) => setNote(e.target.value)} /></Field></div>
      <div className="mt-2 flex items-center gap-3"><Button onClick={save}>Save completeness review</Button>{msg && <span className="text-sm text-emerald-700">{msg}</span>}</div>
      <ErrorBox error={error ?? cov.error} />
      {cov.data && (
        <details className="mt-2 text-xs"><summary className="cursor-pointer">Current coverage records ({cov.data.coverage.length})</summary>
          <ul>{cov.data.coverage.map((c, i) => <li key={i}>{c.level} · {c.scope} · {c.source_label} · {c.date_from}→{c.date_to} · {c.completeness}</li>)}</ul>
        </details>
      )}
    </Card>
  );
}

function History({ onOpen, tick }: { onOpen: (id: number) => void; tick: number }) {
  const { data, error } = useApi<ImportBatch[]>(`/imports?t=${tick}`);
  return (
    <Card title="Import history">
      <ErrorBox error={error} />
      <ul className="flex flex-col gap-1 text-sm">
        {(data ?? []).map((b) => (
          <li key={b.id} className="flex flex-wrap items-center gap-2">
            <button className="text-blue-700 underline" onClick={() => onOpen(b.id)}>#{b.id}</button>
            <span>{b.source_kind}</span>
            <Badge tone={b.status === "confirmed" ? "green" : b.status === "parsed" ? "blue" : "amber"}>{b.status}</Badge>
            {b.extraction_provider && <Badge tone={b.extraction_provider === "mock" ? "amber" : "blue"}>{b.extraction_provider}</Badge>}
            {b.simulated && <Badge tone="amber">simulated</Badge>}
            <span className="text-xs text-slate-500">{b.summary?.rows ?? 0} rows</span>
          </li>
        ))}
        {data?.length === 0 && <li className="text-slate-500">No imports yet.</li>}
      </ul>
    </Card>
  );
}

function Sources() {
  const [batchId, setBatchId] = useState<number | null>(null);
  const [tick, setTick] = useState(0);
  const open = (id: number) => { setBatchId(id); setTick((t) => t + 1); };
  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <div className="flex flex-col gap-4">
        <Connectors onBatch={open} />
        <Upload onBatch={open} />
        <History onOpen={setBatchId} tick={tick} />
      </div>
      <div className="flex flex-col gap-4">
        {batchId ? <ImportReview key={`${batchId}-${tick}`} batchId={batchId} onDone={() => setTick((t) => t + 1)} />
          : <Card title="Preview"><p className="text-sm text-slate-500">Retrieve partner data or upload a file to preview it here before confirming.</p></Card>}
        <Completeness />
      </div>
    </div>
  );
}

export default function SourcesPage() {
  return <Shell role="merchant" active="/merchant/profile">{() => <Sources />}</Shell>;
}
