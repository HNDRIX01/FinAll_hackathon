"use client";

// Inclusion Pay (SIMULATED): choose a registered recipient, enter an amount, confirm, see the receipt
// and what it did for your missions. Category comes from the server directory, never from the payer.

import { useMemo, useState } from "react";
import { Shell } from "@/components/Shell";
import { Badge, Button, Card, ErrorBox, Field, Notice, StatusPill, inputCls, useApi } from "@/components/ui";
import { api, postIdem, type MissionProgress, type Receipt, type Recipient, type SendResult, type Wallet } from "@/lib/api";
import { tnd } from "@/lib/format";

function parseDt(v: string): number | null {
  const n = Number(v.replace(",", "."));
  if (!Number.isFinite(n) || n <= 0) return null;
  return Math.round(n * 1000);
}

function MissionOutcome({ items }: { items: MissionProgress[] }) {
  if (items.length === 0) return <p className="text-sm text-slate-600">This payment does not count for a mission.</p>;
  return (
    <ul className="flex flex-col gap-2">
      {items.map((m) => (
        <li key={m.code} className="rounded border border-slate-200 p-2 text-sm">
          <div className="flex items-center justify-between gap-2">
            <span className="font-medium">{m.title}</span>
            <StatusPill state={m.status} />
          </div>
          <p className="text-slate-700">{m.counted ? `Counted · ${m.progress} of ${m.target}` : m.reason}</p>
          {m.rewards.map((r) => (
            <p key={r.id} className="text-xs text-slate-600">
              {r.kind === "points" ? `${r.points} points` : tnd(r.cash_millimes)} — <StatusPill state={r.status} /> {r.reason && <span>· {r.reason}</span>}
            </p>
          ))}
        </li>
      ))}
    </ul>
  );
}

function ReceiptView({ r }: { r: Receipt }) {
  return (
    <dl className="grid grid-cols-2 gap-1 text-sm">
      <dt className="text-slate-500">Transaction ID</dt><dd className="font-mono">{r.transaction_id} <span className="text-xs text-slate-500">(receipt no. {r.id})</span></dd>
      <dt className="text-slate-500">From</dt><dd>{r.sender.display_name}</dd>
      <dt className="text-slate-500">To</dt><dd>{r.recipient.display_name} <span className="text-xs text-slate-500">({r.recipient.category_label})</span></dd>
      <dt className="text-slate-500">Amount</dt><dd className="font-semibold">{tnd(r.amount_millimes)}</dd>
      <dt className="text-slate-500">Status</dt><dd>{r.status}</dd>
      <dt className="text-slate-500">Type</dt><dd>{r.classification_label}</dd>
      <dt className="text-slate-500">Time</dt><dd>{r.timestamp.replace("T", " ").replace("Z", " UTC")}</dd>
      {r.reference && <><dt className="text-slate-500">Reference</dt><dd>{r.reference}</dd></>}
      {r.reversed_amount_millimes > 0 && <><dt className="text-slate-500">Refunded</dt><dd>{tnd(r.reversed_amount_millimes)}</dd></>}
      <dd className="col-span-2 text-xs text-amber-800">{r.label}</dd>
    </dl>
  );
}

function Send({ onDone }: { onDone: () => void }) {
  const [query, setQuery] = useState("");
  const recipients = useApi<Recipient[]>(`/wallet/recipients${query ? `?query=${encodeURIComponent(query)}` : ""}`);
  const [to, setTo] = useState<Recipient | null>(null);
  const [amount, setAmount] = useState("");
  const [reference, setReference] = useState("");
  const [note, setNote] = useState("");
  const [step, setStep] = useState<"form" | "confirm" | "done">("form");
  const [key, setKey] = useState<string>("");
  const [result, setResult] = useState<SendResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const millimes = useMemo(() => parseDt(amount), [amount]);

  async function confirm() {
    if (!to || !millimes) return;
    setBusy(true);
    setError(null);
    try {
      // The same key is reused if the user retries after a network error: the server never pays twice.
      const out = await postIdem<SendResult>("/wallet/transfers", {
        recipient_id: to.id, amount_millimes: millimes, reference: reference || undefined, note: note || undefined,
      }, key);
      setResult(out);
      setStep("done");
      onDone();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  function reset() {
    setTo(null); setAmount(""); setReference(""); setNote(""); setResult(null); setStep("form"); setError(null);
  }

  if (step === "done" && result) {
    return (
      <Card title="Payment sent ✓">
        <ReceiptView r={result.receipt} />
        <p className="mt-2 text-sm">Available now: <b>{tnd(result.spendable_millimes)}</b></p>
        <h3 className="mt-3 text-sm font-semibold">Missions</h3>
        <MissionOutcome items={result.mission_progress} />
        <div className="mt-3"><Button onClick={reset}>New payment</Button></div>
      </Card>
    );
  }
  if (step === "confirm" && to && millimes) {
    return (
      <Card title="Check and confirm">
        <p className="text-sm">You are sending <b>{tnd(millimes)}</b> to <b>{to.display_name}</b> ({to.category_label}).</p>
        {reference && <p className="text-sm">Reference: {reference}</p>}
        <p className="mt-1 text-xs text-slate-500">Check the name before confirming. Simulated money only.</p>
        <ErrorBox error={error} />
        <div className="mt-3 flex gap-2">
          <Button disabled={busy} onClick={confirm}>{busy ? "Sending…" : "Confirm payment"}</Button>
          <Button variant="secondary" disabled={busy} onClick={() => setStep("form")}>Back</Button>
        </div>
      </Card>
    );
  }
  return (
    <Card title="Send money">
      <div className="flex flex-col gap-3">
        <Field label="Find a registered shop or person">
          <input className={inputCls} placeholder="Name or Inclusion ID" value={query} onChange={(e) => setQuery(e.target.value)} />
        </Field>
        <ErrorBox error={recipients.error} />
        <ul className="grid max-h-64 gap-1 overflow-auto sm:grid-cols-2" aria-label="Recipients">
          {(recipients.data ?? []).map((r) => (
            <li key={r.id}>
              <button onClick={() => setTo(r)} aria-pressed={to?.id === r.id}
                className={`w-full rounded border p-2 text-left text-sm ${to?.id === r.id ? "border-emerald-700 bg-emerald-50" : "border-slate-200 hover:bg-slate-50"}`}>
                <span className="font-medium">{r.display_name}</span>
                <span className="block text-xs text-slate-500">{r.category_label} · {r.public_id}</span>
              </button>
            </li>
          ))}
        </ul>
        <div className="flex flex-wrap gap-3">
          <Field label="Amount (DT)"><input inputMode="decimal" className={`${inputCls} w-32`} value={amount} onChange={(e) => setAmount(e.target.value)} placeholder="25" /></Field>
          <Field label="Reference (optional)" hint="e.g. an order number"><input className={inputCls} maxLength={60} value={reference} onChange={(e) => setReference(e.target.value)} /></Field>
          <Field label="Note (optional)"><input className={inputCls} maxLength={140} value={note} onChange={(e) => setNote(e.target.value)} /></Field>
        </div>
        <Button disabled={!to || !millimes} onClick={() => { setKey(crypto.randomUUID()); setStep("confirm"); }}>Continue</Button>
      </div>
    </Card>
  );
}

function Receive() {
  const [amount, setAmount] = useState("");
  const millimes = parseDt(amount);
  const info = useApi<{ public_id: string; display_name: string; how_it_works: string; label: string; requested_amount_millimes: number | null }>(
    `/wallet/receive-info${millimes ? `?amount_millimes=${millimes}` : ""}`);
  return (
    <Card title="Receive money" className="scroll-mt-20">
      <span id="receive" />
      {info.data && (
        <div className="flex flex-col gap-2 text-sm">
          <p>Your Inclusion ID</p>
          <p className="font-mono text-2xl font-bold tracking-wide">{info.data.public_id}</p>
          <Field label="Ask for an amount (optional, DT)"><input inputMode="decimal" className={`${inputCls} w-32`} value={amount} onChange={(e) => setAmount(e.target.value)} /></Field>
          {info.data.requested_amount_millimes && <p>Requesting <b>{tnd(info.data.requested_amount_millimes)}</b> to {info.data.display_name}</p>}
          <p className="text-slate-700">{info.data.how_it_works}</p>
          <Notice tone="amber">{info.data.label}</Notice>
        </div>
      )}
      <ErrorBox error={info.error} />
    </Card>
  );
}

function History({ tick }: { tick: number }) {
  const h = useApi<{ total: number; items: Receipt[] }>(`/wallet/transfers?limit=50&t=${tick}`);
  const [open, setOpen] = useState<{ receipt: Receipt; mission_progress: MissionProgress[] } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [refund, setRefund] = useState("");
  async function show(id: number) {
    setError(null);
    try { setOpen(await api(`/wallet/transfers/${id}`)); } catch (e) { setError((e as Error).message); }
  }
  async function doRefund() {
    const m = parseDt(refund);
    if (!open || !m) return;
    setError(null);
    try {
      await postIdem(`/wallet/transfers/${open.receipt.id}/refund`, { amount_millimes: m });
      setRefund("");
      await show(open.receipt.id);
      h.reload();
    } catch (e) { setError((e as Error).message); }
  }
  return (
    <Card title="History" className="scroll-mt-20">
      <span id="history" />
      <ErrorBox error={h.error ?? error} />
      <div className="grid gap-4 lg:grid-cols-2">
        <ul className="divide-y divide-slate-100">
          {(h.data?.items ?? []).map((t) => (
            <li key={t.id}>
              <button className="flex w-full items-center justify-between py-2 text-left text-sm hover:bg-slate-50" onClick={() => show(t.id)}>
                <span>
                  <span className="font-medium">{t.direction === "out" ? `To ${t.counterparty_name}` : `From ${t.counterparty_name}`}</span>
                  <span className="block text-xs text-slate-500">{t.date} · {t.classification_label}</span>
                </span>
                <span className={t.direction === "out" ? "" : "text-emerald-700"}>{t.direction === "out" ? "−" : "+"}{tnd(t.amount_millimes)}</span>
              </button>
            </li>
          ))}
          {h.data?.items.length === 0 && <li className="py-2 text-sm text-slate-500">No payments yet.</li>}
        </ul>
        {open && (
          <div className="rounded border border-slate-200 p-3">
            <ReceiptView r={open.receipt} />
            <h3 className="mt-3 text-sm font-semibold">Missions</h3>
            <MissionOutcome items={open.mission_progress} />
            {open.receipt.direction === "in" && open.receipt.kind === "payment" && open.receipt.reversed_amount_millimes < open.receipt.amount_millimes && (
              <div className="mt-3 flex items-end gap-2">
                <Field label="Refund this customer (DT)"><input inputMode="decimal" className={`${inputCls} w-28`} value={refund} onChange={(e) => setRefund(e.target.value)} /></Field>
                <Button variant="secondary" disabled={!parseDt(refund)} onClick={doRefund}>Refund</Button>
              </div>
            )}
            {open.receipt.kind === "reversal" && <Badge tone="gray">Refund</Badge>}
          </div>
        )}
      </div>
    </Card>
  );
}

function Pay() {
  const wallet = useApi<Wallet>("/wallet/me");
  const [tick, setTick] = useState(0);
  return (
    <div className="flex flex-col gap-4">
      {wallet.data && (
        <p className="text-sm text-slate-700">Available to spend: <b className="text-lg">{tnd(wallet.data.spendable_millimes)}</b></p>
      )}
      <div className="grid gap-4 lg:grid-cols-2">
        <Send onDone={() => { wallet.reload(); setTick((t) => t + 1); }} />
        <Receive />
      </div>
      <History tick={tick} />
    </div>
  );
}

export default function PayPage() {
  return <Shell role="merchant" active="/merchant/pay">{() => <Pay />}</Shell>;
}
