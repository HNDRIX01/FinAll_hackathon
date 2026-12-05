"use client";

import { useState } from "react";
import { Shell } from "@/components/Shell";
import { Badge, Button, Card, ConfidenceBadge, ErrorBox, Field, Notice, StateBadge, inputCls, useApi } from "@/components/ui";
import { api, type EventOut } from "@/lib/api";
import { TIER_LABELS, tnd } from "@/lib/format";

const PAGE = 50;
const KINDS = ["sale", "refund", "fee", "payment", "purchase_invoice", "transfer"];
const STATES = ["accepted", "pending_review", "quarantined", "rejected"];
const SOURCES = ["partner_api", "uploaded_partner_export", "document", "ledger_document", "manual_entry", "app_settled"];

function toMillimes(tndText: string): number {
  // Merchant types TND with "." or "," as decimal separator; integer millimes are sent to the API.
  const v = Number(tndText.replace(/\s/g, "").replace(",", "."));
  return Number.isFinite(v) ? Math.round(v * 1000) : NaN;
}

function Detail({ id }: { id: number }) {
  const { data, error } = useApi<EventOut>(`/transactions/${id}`);
  if (error) return <ErrorBox error={error} />;
  if (!data) return <p className="text-sm text-slate-500">Loading…</p>;
  return (
    <div className="flex flex-col gap-2 text-sm">
      <div className="flex flex-wrap items-center gap-2">
        <StateBadge state={data.canonical_state} />
        <ConfidenceBadge value={data.confidence} verified={data.independently_verified} />
        {data.simulated && <Badge tone="amber">simulated source</Badge>}
      </div>
      <p><b>{tnd(data.amount_millimes)}</b> · {data.event_date} · {data.kind}/{data.category} · flow {data.flow} · status {data.status}</p>
      <p className="text-xs text-slate-600">{data.description}</p>
      <p className="font-mono text-xs text-slate-500">{data.external_namespace} · {data.external_ref}</p>
      <h3 className="mt-2 font-medium">Evidence provenance ({data.evidence?.length ?? 0})</h3>
      <ul className="flex flex-col gap-2">
        {(data.evidence ?? []).map((ev) => (
          <li key={ev.id} className="rounded border border-slate-200 p-2 text-xs">
            <div className="flex flex-wrap items-center gap-2">
              <Badge tone={ev.role === "conflicting" ? "red" : ev.role === "primary" ? "blue" : "gray"}>{ev.role}</Badge>
              <span className="font-medium">{ev.source_kind}</span>
              <span>{TIER_LABELS[ev.tier_code] ?? ev.tier_label ?? ev.tier_code}</span>
              <ConfidenceBadge value={ev.adjusted_confidence} verified={ev.independently_verified} />
              <Badge tone={ev.review_status === "accepted" ? "green" : "amber"}>{ev.review_status}</Badge>
            </div>
            <div className="mt-1 text-slate-600">Base {ev.base_confidence ?? "—"} · verification: {ev.verification_method}</div>
            {ev.penalties.length > 0 && <ul className="list-disc pl-4 text-amber-900">{ev.penalties.map((p) => <li key={p.code}>−{p.points}: {p.reason}</li>)}</ul>}
            {ev.reasons.length > 0 && <ul className="list-disc pl-4 text-slate-700">{ev.reasons.map((r) => <li key={r}>{r}</li>)}</ul>}
          </li>
        ))}
      </ul>
      <p className="text-xs text-slate-500">Event confidence = the best accepted source. Corroborating sources raise confidence but never add the amount twice.</p>
    </div>
  );
}

function History() {
  const [filters, setFilters] = useState({ state: "", kind: "", source_kind: "", from: "", to: "" });
  const [applied, setApplied] = useState(filters);
  const [offset, setOffset] = useState(0);
  const [selected, setSelected] = useState<number | null>(null);
  const qs = new URLSearchParams(Object.entries(applied).filter(([, v]) => v));
  qs.set("limit", String(PAGE));
  qs.set("offset", String(offset));
  const { data, error, loading } = useApi<{ total: number; items: EventOut[] }>(`/transactions?${qs}`);

  const sel = (key: keyof typeof filters, opts: string[]) => (
    <select className={inputCls} value={filters[key]} onChange={(e) => setFilters({ ...filters, [key]: e.target.value })}>
      <option value="">all</option>
      {opts.map((o) => <option key={o}>{o}</option>)}
    </select>
  );
  return (
    <div className="grid gap-4 xl:grid-cols-[1fr_420px]">
      <Card title={`Canonical history${data ? ` (${data.total})` : ""}`}>
        <div className="mb-3 flex flex-wrap items-end gap-3">
          <Field label="State">{sel("state", STATES)}</Field>
          <Field label="Kind">{sel("kind", KINDS)}</Field>
          <Field label="Source">{sel("source_kind", SOURCES)}</Field>
          <Field label="From"><input type="date" className={inputCls} value={filters.from} onChange={(e) => setFilters({ ...filters, from: e.target.value })} /></Field>
          <Field label="To"><input type="date" className={inputCls} value={filters.to} onChange={(e) => setFilters({ ...filters, to: e.target.value })} /></Field>
          <Button variant="secondary" onClick={() => { setApplied(filters); setOffset(0); }}>Apply</Button>
        </div>
        <ErrorBox error={error} />
        {loading && <p className="text-sm text-slate-500">Loading…</p>}
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead className="text-left text-slate-500">
              <tr><th className="py-1">Date</th><th>Kind / category</th><th className="text-right">Amount</th><th>Flow</th><th>State</th><th>Best source</th><th>Confidence</th></tr>
            </thead>
            <tbody>
              {(data?.items ?? []).map((e) => (
                <tr key={e.id} onClick={() => setSelected(e.id)}
                  className={`cursor-pointer border-t border-slate-100 hover:bg-slate-50 ${selected === e.id ? "bg-blue-50" : ""}`}>
                  <td className="py-1 whitespace-nowrap">{e.event_date}</td>
                  <td>{e.kind} / {e.category}</td>
                  <td className="text-right tabular-nums whitespace-nowrap">{tnd(e.amount_millimes)}</td>
                  <td>{e.flow}</td>
                  <td><StateBadge state={e.canonical_state} /></td>
                  <td>{e.best_source_kind ?? "—"}</td>
                  <td><ConfidenceBadge value={e.confidence} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {data && data.total > PAGE && (
          <div className="mt-2 flex items-center gap-2 text-xs">
            <Button variant="secondary" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - PAGE))}>Previous</Button>
            <span>{offset + 1}–{Math.min(offset + PAGE, data.total)} of {data.total}</span>
            <Button variant="secondary" disabled={offset + PAGE >= data.total} onClick={() => setOffset(offset + PAGE)}>Next</Button>
          </div>
        )}
        <p className="mt-2 text-xs text-slate-500">Noncash rows (COD sales, fees, invoices) describe activity; cash flow comes from payouts and payments, so nothing is counted twice.</p>
      </Card>
      <Card title="Transaction detail">
        {selected ? <Detail key={selected} id={selected} /> : <p className="text-sm text-slate-500">Select a row to see its sources, tier, penalties and reasons.</p>}
      </Card>
    </div>
  );
}

type Payment = { id: number; kind: string; direction: string; amount_millimes: number; counterparty_label: string; status: string; value_date: string; original_payment_id: number | null; label: string };

function DemoPayments() {
  const { data, error, reload } = useApi<{ payments: Payment[]; demo_balance_millimes: number; label: string }>("/demo/payments");
  const [form, setForm] = useState({ kind: "sale", amount: "45.500", counterparty: "Synthetic customer", outcome: "settled", original: "" });
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  async function run(fn: () => Promise<string>) {
    setErr(null);
    setMsg(null);
    try { setMsg(await fn()); reload(); } catch (e) { setErr((e as Error).message); }
  }
  const create = () => run(async () => {
    const amount = toMillimes(form.amount);
    if (!Number.isFinite(amount) || amount <= 0) throw new Error("Enter a positive TND amount, e.g. 45.500");
    const p = await api<Payment & { created: boolean }>("/demo/payments", {
      method: "POST", json: {
        idempotency_key: `ui-${crypto.randomUUID()}`, kind: form.kind, amount_millimes: amount,
        counterparty_label: form.counterparty, outcome: form.outcome,
        original_payment_id: form.kind === "refund" && form.original ? Number(form.original) : null,
      },
    });
    return `Payment #${p.id} ${p.status}${p.status === "pending" ? " — excluded from indicators until settled" : ""}.`;
  });
  const callback = (p: Payment, status: "settled" | "failed") => run(async () => {
    const out = await api<Payment>(`/demo/payments/${p.id}/callback`, { method: "POST", json: { callback_id: `ui-cb-${crypto.randomUUID()}`, status } });
    return `Payment #${out.id} is now ${out.status}.`;
  });

  return (
    <Card title="Demo in-app payments (simulated)">
      <Notice tone="amber">{data?.label ?? "SIMULATED balance of synthetic test funds; not a wallet or real money"}</Notice>
      <p className="mt-2 text-sm">Demo balance: <b>{tnd(data?.demo_balance_millimes ?? 0)}</b></p>
      <div className="mt-2 flex flex-wrap items-end gap-2">
        <Field label="Kind">
          <select className={inputCls} value={form.kind} onChange={(e) => setForm({ ...form, kind: e.target.value })}>
            <option value="sale">sale (customer pays merchant)</option>
            <option value="own_account_transfer">own-account transfer (not revenue)</option>
            <option value="refund">refund of an earlier sale</option>
          </select>
        </Field>
        <Field label="Amount (TND)"><input className={`${inputCls} w-24`} value={form.amount} onChange={(e) => setForm({ ...form, amount: e.target.value })} /></Field>
        <Field label="Counterparty"><input className={`${inputCls} w-40`} value={form.counterparty} onChange={(e) => setForm({ ...form, counterparty: e.target.value })} /></Field>
        <Field label="Outcome">
          <select className={inputCls} value={form.outcome} onChange={(e) => setForm({ ...form, outcome: e.target.value })}>
            {["settled", "pending", "failed"].map((o) => <option key={o}>{o}</option>)}
          </select>
        </Field>
        {form.kind === "refund" && <Field label="Original payment #"><input className={`${inputCls} w-20`} value={form.original} onChange={(e) => setForm({ ...form, original: e.target.value.replace(/\D/g, "") })} /></Field>}
        <Button onClick={create}>Simulate payment</Button>
      </div>
      {msg && <p className="mt-2 text-sm text-emerald-700">{msg}</p>}
      <ErrorBox error={err ?? error} />
      <ul className="mt-3 flex max-h-64 flex-col gap-1 overflow-y-auto text-xs">
        {(data?.payments ?? []).map((p) => (
          <li key={p.id} className="flex flex-wrap items-center gap-2">
            <span>#{p.id}</span><span>{p.value_date}</span><span>{p.kind}</span>
            <span className="tabular-nums">{p.direction === "out" ? "−" : "+"}{tnd(p.amount_millimes)}</span>
            <Badge tone={p.status === "settled" ? "green" : p.status === "pending" ? "amber" : "red"}>{p.status}</Badge>
            {p.status === "pending" && (
              <>
                <button className="text-blue-700 underline" onClick={() => callback(p, "settled")}>callback: settled</button>
                <button className="text-red-700 underline" onClick={() => callback(p, "failed")}>callback: failed</button>
              </>
            )}
          </li>
        ))}
      </ul>
    </Card>
  );
}

function ManualEntry() {
  const [form, setForm] = useState({ date: "", kind: "sale", amount: "", description: "" });
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  async function save() {
    setErr(null);
    setMsg(null);
    try {
      const amount = toMillimes(form.amount);
      if (!form.date) throw new Error("Choose a date");
      if (!Number.isFinite(amount) || amount <= 0) throw new Error("Enter a positive TND amount");
      await api("/ledger/entries", { method: "POST", json: { entry_date: form.date, kind: form.kind, amount_millimes: amount, description: form.description, idempotency_key: `ui-${crypto.randomUUID()}` } });
      setMsg("Saved as a self-reported entry (30% source confidence, not verified).");
      setForm({ ...form, amount: "", description: "" });
    } catch (e) {
      setErr((e as Error).message);
    }
  }
  return (
    <Card title="Manual ledger entry (self-reported)">
      <div className="flex flex-wrap items-end gap-2">
        <Field label="Date"><input type="date" className={inputCls} value={form.date} onChange={(e) => setForm({ ...form, date: e.target.value })} /></Field>
        <Field label="Kind">
          <select className={inputCls} value={form.kind} onChange={(e) => setForm({ ...form, kind: e.target.value })}>
            <option value="sale">cash sale</option><option value="expense">cash expense</option>
          </select>
        </Field>
        <Field label="Amount (TND)"><input className={`${inputCls} w-24`} value={form.amount} onChange={(e) => setForm({ ...form, amount: e.target.value })} /></Field>
        <Field label="Description"><input className={`${inputCls} w-48`} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} /></Field>
        <Button onClick={save}>Add entry</Button>
      </div>
      {msg && <p className="mt-2 text-sm text-emerald-700">{msg}</p>}
      <ErrorBox error={err} />
    </Card>
  );
}

export default function TransactionsPage() {
  return (
    <Shell role="merchant" active="/merchant/transactions">
      {() => (
        <div className="flex flex-col gap-4">
          <History />
          <div className="grid gap-4 lg:grid-cols-2">
            <DemoPayments />
            <ManualEntry />
          </div>
        </div>
      )}
    </Shell>
  );
}
