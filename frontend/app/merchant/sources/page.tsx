"use client";

// Partner connections and missing months (D36). Uploading documents moved to /merchant/records/add; a partner
// retrieval opens the same review page as an upload, so every import is checked and confirmed one way.

import { useRouter } from "next/navigation";
import { useState } from "react";
import { Shell } from "@/components/Shell";
import { Badge, Button, Card, ErrorBox, Field, Notice, inputCls, useApi } from "@/components/ui";
import { api, type ImportBatch } from "@/lib/api";

type Partner = { id: string; kind: string; display_name: string; connector_available: boolean; linked_account: boolean; label: string; description: string };
type Consent = { id: number; partner_id: string; scope: string; purpose: string; date_from: string; date_to: string; expires_at: string; state: string };

const DEMO_FROM = "2024-12-01";
const DEMO_TO = "2026-11-30";

function Connectors() {
  const router = useRouter();
  const onBatch = (id: number) => router.push(`/merchant/records/review#${id}`);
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
    <Card title="Connect a partner">
      <Notice tone="amber">Simulated courier and supplier partners with synthetic records. No real partner is contacted. Records are fetched only with your permission, for the dates and purpose you set.</Notice>
      <div className="mt-3 flex flex-wrap items-end gap-3">
        <Field label="Records from"><input type="date" className={inputCls} value={form.from} onChange={(e) => setForm({ ...form, from: e.target.value })} /></Field>
        <Field label="to"><input type="date" className={inputCls} value={form.to} onChange={(e) => setForm({ ...form, to: e.target.value })} /></Field>
        <Field label="Purpose"><input className={`${inputCls} w-full sm:w-80`} value={form.purpose} onChange={(e) => setForm({ ...form, purpose: e.target.value })} /></Field>
      </div>
      <ul className="mt-3 flex flex-col gap-2">
        {(partners.data ?? []).map((p) => {
          const c = consentFor(p);
          return (
            <li key={p.id} className="flex flex-wrap items-center gap-2 rounded border border-slate-200 p-2 text-sm">
              <span className="font-medium">{p.display_name}</span>
              <Badge tone="amber">{p.label}</Badge>
              {!p.connector_available && <Badge>Upload their export file instead</Badge>}
              {p.connector_available && !p.linked_account && <Badge tone="red">No linked account</Badge>}
              <span className="ml-auto flex gap-2">
                {p.connector_available && p.linked_account && !c && (
                  <Button variant="secondary" disabled={busy} onClick={() => run(async () => {
                    await api("/consents", { method: "POST", json: { partner_id: p.id, scope: p.kind === "delivery" ? "delivery_history" : "supplier_invoices", purpose: form.purpose, date_from: form.from, date_to: form.to } });
                    consents.reload();
                  })}>Give permission</Button>
                )}
                {c && (
                  <>
                    <span className="text-sm text-ink-muted">Allowed for {c.date_from} to {c.date_to}</span>
                    <Button disabled={busy} onClick={() => run(async () => {
                      const b = await api<ImportBatch>("/imports/partners", { method: "POST", json: { partner_id: p.id, consent_id: c.id, date_from: c.date_from, date_to: c.date_to } });
                      onBatch(b.id);
                    })}>Get records and check them</Button>
                    <Button variant="danger" disabled={busy} onClick={() => run(async () => { await api(`/consents/${c.id}`, { method: "DELETE" }); consents.reload(); })}>Stop permission</Button>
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
      setMsg("Saved.");
      cov.reload();
    } catch (e) {
      setError((e as Error).message);
    }
  }
  const setRow = (i: number, patch: Partial<(typeof rec)[number]>) => setRec(rec.map((x, j) => (j === i ? { ...x, ...patch } : x)));
  const CHECKS: { key: keyof typeof flags; label: string }[] = [
    { key: "sales", label: "My sales records are complete for these months" },
    { key: "expenses", label: "My expense records are complete for these months" },
    { key: "obligations", label: "My bills and loans are complete for these months" },
    { key: "expRev", label: "I checked my usual business expenses" },
    { key: "oblRev", label: "I listed all my regular payments below" },
  ];
  return (
    <Card title="Missing months and regular payments">
      <p className="text-[0.9375rem] text-ink-muted">A month without records counts as unknown, not as zero. Say which months your records fully cover, and list regular payments that are not in your records yet. Partners see this as information you provided.</p>
      <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2">
        <Field label="Covered from"><input type="date" className={inputCls} value={from} onChange={(e) => setFrom(e.target.value)} /></Field>
        <Field label="Covered to"><input type="date" className={inputCls} value={to} onChange={(e) => setTo(e.target.value)} /></Field>
      </div>
      <fieldset className="mt-4 flex flex-col gap-1">
        <legend className="mb-1 text-[0.9375rem] font-bold text-ink">For these months</legend>
        {CHECKS.map((c) => (
          <label key={c.key} className="flex min-h-11 items-center gap-3 text-[0.9375rem] text-ink">
            <input type="checkbox" checked={flags[c.key]} onChange={(e) => setFlags({ ...flags, [c.key]: e.target.checked })} />{c.label}
          </label>
        ))}
      </fieldset>
      <h3 className="mt-5 text-base font-bold text-navy">Regular payments</h3>
      <ul className="mt-2 flex flex-col gap-3">
        {rec.map((r, i) => (
          <li key={i}>
            <fieldset className="grid grid-cols-1 gap-3 rounded-xl border border-line p-3 sm:grid-cols-2">
              <legend className="px-1 text-sm font-bold text-ink-muted">Payment {i + 1}</legend>
              <div className="sm:col-span-2"><Field label="What is it?"><input className={`${inputCls} w-full`} value={r.label} onChange={(e) => setRow(i, { label: e.target.value })} /></Field></div>
              <Field label="Type">
                <select className={inputCls} value={r.category} onChange={(e) => setRow(i, { category: e.target.value })}>
                  {[["rent", "Rent"], ["loan_installment", "Loan repayment"], ["household", "Household"], ["utilities", "Bills (water, power, phone)"], ["other", "Other"]].map(([v, l]) => <option key={v} value={v}>{l}</option>)}
                </select>
              </Field>
              <Field label="Amount per month (DT)"><input inputMode="decimal" className={inputCls} value={r.monthly_tnd} onChange={(e) => setRow(i, { monthly_tnd: e.target.value })} /></Field>
              <Field label="Started"><input type="date" className={inputCls} value={r.start_date} onChange={(e) => setRow(i, { start_date: e.target.value })} /></Field>
              <Field label="Ends (optional)"><input type="date" className={inputCls} value={r.end_date} onChange={(e) => setRow(i, { end_date: e.target.value })} /></Field>
              <label className="flex min-h-11 items-center gap-3 text-[0.9375rem] text-ink sm:col-span-2">
                <input type="checkbox" checked={r.included} onChange={(e) => setRow(i, { included: e.target.checked })} />It is already in my records (so it is not counted twice)
              </label>
              <div className="sm:col-span-2"><button type="button" className="inline-flex min-h-10 items-center text-[0.9375rem] font-bold text-red-700 underline" onClick={() => setRec(rec.filter((_, j) => j !== i))}>Remove this payment</button></div>
            </fieldset>
          </li>
        ))}
      </ul>
      <button type="button" className="mt-2 inline-flex min-h-10 items-center gap-1 text-[0.9375rem] font-bold text-teal-ink underline" onClick={() => setRec([...rec, { label: "", category: "other", monthly_tnd: "", start_date: DEMO_FROM, end_date: "", included: false }])}>Add a regular payment</button>
      <div className="mt-4"><Field label="Note (optional)"><input className={`${inputCls} w-full`} value={note} onChange={(e) => setNote(e.target.value)} /></Field></div>
      <div className="mt-4 flex flex-wrap items-center gap-3"><Button onClick={save}>Save</Button>{msg && <span role="status" className="font-semibold text-success">{msg}</span>}</div>
      <ErrorBox error={error ?? cov.error} />
      {cov.data && (
        <details className="mt-3 text-sm text-ink-muted"><summary className="inline-flex min-h-9 items-center font-bold text-teal-ink">What is saved now ({cov.data.coverage.length})</summary>
          <ul className="mt-1 flex flex-col gap-1">{cov.data.coverage.map((c, i) => <li key={i}>{c.scope} · {c.source_label} · {c.date_from} to {c.date_to} · {c.completeness}</li>)}</ul>
        </details>
      )}
    </Card>
  );
}

function Sources() {
  return (
    <div className="flex max-w-3xl flex-col gap-4">
      <Connectors />
      <Completeness />
    </div>
  );
}

export default function SourcesPage() {
  return (
    <Shell role="merchant" active="/merchant/records" back={{ href: "/merchant/records", label: "History" }}
      title="Partner connections and missing months" intro="Bring in records from your delivery or supplier partner, and tell us which months your records fully cover.">
      {() => <Sources />}
    </Shell>
  );
}
