"use client";

// Inclusion Pay (SIMULATED). Send is three short steps (who, how much, review) with the recipient, amount,
// currency, fee and the simulation notice together before Confirm. Receive and Recent (wallet payments, with
// refunds) sit beside it as tabs (#receive, #recent; the old #history link still opens Recent). The full money
// history is the History destination (/merchant/records). Categories come from the server directory.

import Link from "next/link";
import { useEffect, useMemo, useRef, useState, type KeyboardEvent } from "react";
import { Icon } from "@/components/Icon";
import { Shell } from "@/components/Shell";
import {
  Amount, Badge, Button, EmptyState, ErrorBox, Field, Loading, Notice, Points, StatusPill, buttonCls, inputCls, useApi,
} from "@/components/ui";
import { api, postIdem, type MissionProgress, type Receipt, type Recipient, type SendResult, type Wallet } from "@/lib/api";
import { displayName, formatDate, money, parseDt, tnd } from "@/lib/format";

type Tab = "send" | "receive" | "recent";
const TABS: { id: Tab; label: string }[] = [
  { id: "send", label: "Send" },
  { id: "receive", label: "Receive" },
  { id: "recent", label: "Recent" },
];

/* ------------------------------------------------------------------ mission outcome */

function MissionOutcome({ items }: { items: MissionProgress[] }) {
  if (items.length === 0) return <p className="text-[0.9375rem] text-ink-muted">This payment does not count for a mission.</p>;
  return (
    <ul className="flex flex-col divide-y divide-line">
      {items.map((m) => (
        <li key={m.code} className="flex flex-col gap-1 py-2.5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="font-bold text-ink">{m.title}</span>
            <StatusPill state={m.status} />
          </div>
          <p className="text-[0.9375rem] text-ink-muted">{m.counted ? `Counted: ${m.progress} of ${m.target}` : m.reason}</p>
          {m.rewards.map((r) => (
            <p key={r.id} className="flex flex-wrap items-center gap-2 text-[0.9375rem]">
              {r.kind === "points" ? <Points value={r.points ?? 0} /> : <Amount millimes={r.cash_millimes ?? 0} className="font-bold text-ink" />}
              <StatusPill state={r.status} />
              {r.reason && <span className="text-sm text-ink-muted">{r.reason}</span>}
            </p>
          ))}
        </li>
      ))}
    </ul>
  );
}

function ReceiptDetails({ r }: { r: Receipt }) {
  return (
    <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1.5 text-[0.9375rem]">
      <dt className="text-ink-muted">Receipt no.</dt><dd className="amount break-all">{r.transaction_id} <span className="text-ink-muted">(#{r.id})</span></dd>
      <dt className="text-ink-muted">From</dt><dd>{displayName(r.sender.display_name)}</dd>
      <dt className="text-ink-muted">To</dt><dd>{displayName(r.recipient.display_name)} <span className="text-ink-muted">({r.recipient.category_label})</span></dd>
      <dt className="text-ink-muted">Amount</dt><dd><Amount millimes={r.amount_millimes} full className="font-bold" /></dd>
      <dt className="text-ink-muted">Status</dt><dd>{r.status}</dd>
      <dt className="text-ink-muted">Type</dt><dd>{r.classification_label}</dd>
      <dt className="text-ink-muted">Time</dt><dd className="amount">{r.timestamp.replace("T", " ").replace("Z", " UTC").slice(0, 20)}</dd>
      {r.reference && <><dt className="text-ink-muted">Reference</dt><dd className="break-all">{r.reference}</dd></>}
      {r.reversed_amount_millimes > 0 && <><dt className="text-ink-muted">Refunded</dt><dd><Amount millimes={r.reversed_amount_millimes} full /></dd></>}
      <dd className="col-span-2 mt-1 text-sm text-ink-muted">{r.label}</dd>
    </dl>
  );
}

/* ------------------------------------------------------------------ send */

const STEPS = ["Who", "How much", "Review"] as const;

function Stepper({ step }: { step: number }) {
  return (
    <ol className="flex flex-wrap items-center gap-x-2 gap-y-1 text-sm" aria-label="Payment steps">
      {STEPS.map((s, i) => (
        <li key={s} aria-current={i === step ? "step" : undefined}
          className={`flex items-center gap-1.5 ${i === step ? "font-bold text-navy" : i < step ? "text-teal-ink" : "text-ink-muted"}`}>
          <span className={`grid h-6 w-6 place-items-center rounded-full text-[0.8125rem] font-bold ${i === step ? "bg-navy text-ivory" : i < step ? "bg-emerald-100 text-teal-ink" : "bg-slate-200 text-slate-800"}`}>
            {i < step ? <Icon name="check" size={14} strokeWidth={2.5} /> : i + 1}
          </span>
          {s}
          {i < STEPS.length - 1 && <span aria-hidden className="mx-1 h-px w-4 bg-slate-300 sm:w-8" />}
        </li>
      ))}
    </ol>
  );
}

const GROUPS: { title: string; test: (r: Recipient) => boolean }[] = [
  { title: "Shops and services", test: (r) => r.kind.startsWith("registered business") },
  { title: "Inclusion users", test: (r) => r.kind.startsWith("Inclusion user") },
  { title: "People", test: (r) => r.kind.startsWith("person") },
];

function PickRecipient({ onPick }: { onPick: (r: Recipient) => void }) {
  const [query, setQuery] = useState("");
  const list = useApi<Recipient[]>(`/wallet/recipients${query ? `?query=${encodeURIComponent(query)}` : ""}`);
  const rows = list.data ?? [];
  const other = rows.filter((r) => !GROUPS.some((g) => g.test(r)));
  return (
    <div className="flex flex-col gap-4">
      <Field label="Search by name or Inclusion ID">
        <span className="relative">
          <Icon name="search" size={18} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-ink-muted" />
          <input className={`${inputCls} w-full pl-10`} type="search" name="recipient-search" autoComplete="off" spellCheck={false} value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Grocery, café, a name…" />
        </span>
      </Field>
      <ErrorBox error={list.error} onRetry={list.reload} />
      {list.loading && <Loading label="Loading recipients" />}
      {list.data && rows.length === 0 && (
        <EmptyState icon="search" title={`No one found for “${query}”`}>Check the spelling, or ask the person for their Inclusion ID (it starts with INC-).</EmptyState>
      )}
      {[...GROUPS.map((g) => ({ title: g.title, items: rows.filter(g.test) })), { title: "Other", items: other }].filter((g) => g.items.length).map((g) => (
        <div key={g.title}>
          <h3 className="mb-1.5 text-[0.9375rem] font-bold text-ink-muted">{g.title}</h3>
          <ul className="divide-y divide-line overflow-hidden rounded-2xl border border-line bg-paper">
            {g.items.map((r) => (
              <li key={r.id}>
                <button type="button" onClick={() => onPick(r)}
                  className="flex min-h-14 w-full items-center gap-3 px-4 py-2.5 text-left transition-colors duration-150 hover:bg-[#f5f2e2] focus-visible:bg-[#f5f2e2]">
                  <span aria-hidden className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-slate-100 font-bold text-navy">{displayName(r.display_name).charAt(0)}</span>
                  <span className="min-w-0 flex-1">
                    <span className="block truncate font-bold text-ink">{displayName(r.display_name)}</span>
                    <span className="block truncate text-sm text-ink-muted">{r.category_label} · <span className="amount">{r.public_id}</span></span>
                  </span>
                  <Icon name="chevronRight" size={18} className="text-ink-muted" />
                </button>
              </li>
            ))}
          </ul>
        </div>
      ))}
    </div>
  );
}

const QUICK = [5000, 10000, 20000, 50000];

function Send({ spendable, onSent }: { spendable: number; onSent: () => void }) {
  const [step, setStep] = useState(0);
  const [to, setTo] = useState<Recipient | null>(null);
  const [amount, setAmount] = useState("");
  const [reference, setReference] = useState("");
  const [note, setNote] = useState("");
  const [amountError, setAmountError] = useState<string | null>(null);
  const [key, setKey] = useState("");
  const [result, setResult] = useState<SendResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const millimes = useMemo(() => parseDt(amount), [amount]);
  const headingRef = useRef<HTMLHeadingElement>(null);
  const errorRef = useRef<HTMLDivElement>(null);
  const amountRef = useRef<HTMLInputElement>(null);
  const firstRender = useRef(true);
  useEffect(() => { if (error) errorRef.current?.focus(); }, [error]);

  // Move focus to what just appeared: the amount field on step 2, otherwise the step or result heading.
  useEffect(() => {
    if (firstRender.current) { firstRender.current = false; return; }
    if (!result && step === 1) amountRef.current?.focus();
    else headingRef.current?.focus();
  }, [step, result]);

  function toReview() {
    if (!millimes) { setAmountError("Enter how much to send, for example 25."); amountRef.current?.focus(); return; }
    if (millimes > spendable) { setAmountError(`That is more than you can spend (${money(spendable)}). Enter a smaller amount.`); amountRef.current?.focus(); return; }
    setAmountError(null);
    setKey(crypto.randomUUID()); // one key per reviewed payment: retrying after an error never pays twice
    setError(null);
    setStep(2);
  }

  async function confirm() {
    if (!to || !millimes) return;
    setBusy(true);
    setError(null);
    try {
      const out = await postIdem<SendResult>("/wallet/transfers", {
        recipient_id: to.id, amount_millimes: millimes, reference: reference || undefined, note: note || undefined,
      }, key);
      setResult(out);
      onSent();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  function reset() {
    setTo(null); setAmount(""); setReference(""); setNote(""); setResult(null); setStep(0); setError(null); setAmountError(null);
  }

  if (result) {
    const r = result.receipt;
    return (
      <section aria-labelledby="sent-title" className="settle-in flex flex-col gap-4">
        <div className="rounded-2xl border border-success-line bg-success-soft p-5">
          <div className="flex items-start gap-3">
            <span className="grid h-10 w-10 shrink-0 place-items-center rounded-full bg-success text-white"><Icon name="check" size={22} strokeWidth={2.5} /></span>
            <div className="min-w-0">
              <h2 id="sent-title" ref={headingRef} tabIndex={-1} className="text-xl font-extrabold text-navy focus:outline-none">
                Sent {money(r.amount_millimes)} to {displayName(r.recipient.display_name)}
              </h2>
              <p className="text-[0.9375rem] text-ink">{result.replayed ? "This payment was already sent; nothing was charged twice." : "The payment is complete."} You can now spend <span className="amount font-bold">{money(result.spendable_millimes)}</span>.</p>
            </div>
          </div>
        </div>
        <div className="rounded-2xl border border-line bg-paper p-4">
          <h3 className="mb-1 font-bold text-navy">What it did for your missions</h3>
          <MissionOutcome items={result.mission_progress} />
        </div>
        <details className="group rounded-2xl border border-line bg-paper p-4">
          <summary className="flex min-h-8 items-center justify-between gap-2 font-bold text-navy">Receipt details<Icon name="chevronDown" size={18} className="transition-transform duration-150 group-open:rotate-180" /></summary>
          <div className="mt-3"><ReceiptDetails r={r} /></div>
        </details>
        <div className="flex flex-wrap gap-2">
          <Button variant="primary" onClick={reset}><Icon name="send" size={18} />Send another payment</Button>
          <Link href="/merchant" className={buttonCls("secondary", "md", "no-underline")}>Back to home</Link>
        </div>
        <Link href="/merchant/learn#payment_safety" className="inline-flex min-h-10 items-center gap-2 text-[0.9375rem] font-bold text-teal-ink"><Icon name="book" size={18} />3-minute lesson: pay digitally, safely</Link>
      </section>
    );
  }

  const title = ["Who are you paying?", "How much are you sending?", "Check and confirm"][step];
  return (
    <section aria-labelledby="send-title" className="flex flex-col gap-4">
      <Stepper step={step} />
      <h2 id="send-title" ref={headingRef} tabIndex={-1} className="text-xl font-extrabold text-navy focus:outline-none">{title}</h2>

      {step === 0 && <PickRecipient onPick={(r) => { setTo(r); setStep(1); }} />}

      {step > 0 && to && (
        <div className="flex items-center gap-3 rounded-2xl border border-line bg-paper p-3">
          <span aria-hidden className="grid h-10 w-10 shrink-0 place-items-center rounded-full bg-slate-100 font-bold text-navy">{displayName(to.display_name).charAt(0)}</span>
          <div className="min-w-0 flex-1">
            <p className="truncate font-bold text-ink">{displayName(to.display_name)}</p>
            <p className="truncate text-sm text-ink-muted">{to.category_label} · <span className="amount">{to.public_id}</span></p>
          </div>
          <Button variant="quiet" size="sm" onClick={() => setStep(0)}>Change</Button>
        </div>
      )}

      {step === 1 && (
        <form noValidate onSubmit={(e) => { e.preventDefault(); toReview(); }} className="flex flex-col gap-4">
          <Field label="Amount in dinars (DT)" error={amountError} hint={`You can spend up to ${money(spendable)}.`}>
            <span className="relative">
              <input ref={amountRef} name="amount" inputMode="decimal" autoComplete="off" value={amount} aria-invalid={amountError ? true : undefined}
                onChange={(e) => { setAmount(e.target.value); setAmountError(null); }} placeholder="0"
                className={`${inputCls} amount min-h-16 w-full pr-14 text-[2rem] font-extrabold tracking-[-0.02em]`} />
              <span className="pointer-events-none absolute right-4 top-1/2 -translate-y-1/2 text-xl font-bold text-ink-muted">DT</span>
            </span>
          </Field>
          <div className="flex flex-wrap gap-2" role="group" aria-label="Quick amounts">
            {QUICK.filter((q) => q <= spendable).map((q) => (
              <button key={q} type="button" onClick={() => { setAmount(String(q / 1000)); setAmountError(null); }} aria-pressed={millimes === q}
                className={`amount min-h-11 rounded-full border px-4 font-bold transition-colors duration-150 ${millimes === q ? "border-navy bg-navy text-ivory" : "border-slate-300 bg-paper text-ink hover:border-navy"}`}>
                {money(q)}
              </button>
            ))}
          </div>
          <details className="group rounded-2xl border border-line bg-paper p-4" open={Boolean(reference || note)}>
            <summary className="flex min-h-8 items-center justify-between gap-2 font-bold text-navy">Add a reference or note (optional)<Icon name="chevronDown" size={18} className="transition-transform duration-150 group-open:rotate-180" /></summary>
            <div className="mt-3 grid gap-3 sm:grid-cols-2">
              <Field label="Reference" hint="For example an order number."><input name="reference" autoComplete="off" className={`${inputCls} w-full`} maxLength={60} value={reference} onChange={(e) => setReference(e.target.value)} /></Field>
              <Field label="Note for yourself"><input name="note" autoComplete="off" className={`${inputCls} w-full`} maxLength={140} value={note} onChange={(e) => setNote(e.target.value)} /></Field>
            </div>
          </details>
          <div className="sticky bottom-[calc(4.25rem+env(safe-area-inset-bottom))] z-20 -mx-4 flex gap-2 border-t border-line bg-ivory/95 px-4 py-3 backdrop-blur-sm sm:static sm:mx-0 sm:border-0 sm:bg-transparent sm:p-0">
            <Button variant="secondary" onClick={() => setStep(0)}>Back</Button>
            <Button type="submit" variant="primary" className="flex-1 sm:flex-none">Review payment<Icon name="arrowRight" size={18} /></Button>
          </div>
        </form>
      )}

      {step === 2 && to && millimes && (
        <div className="flex flex-col gap-4">
          <dl className="divide-y divide-line overflow-hidden rounded-2xl border border-line bg-paper text-[0.9375rem]">
            <div className="flex items-baseline justify-between gap-4 px-4 py-3"><dt className="text-ink-muted">You send</dt><dd><Amount millimes={millimes} full className="text-xl font-extrabold text-navy" /></dd></div>
            <div className="flex items-baseline justify-between gap-4 px-4 py-3"><dt className="text-ink-muted">To</dt><dd className="min-w-0 text-right font-bold text-ink">{displayName(to.display_name)}<span className="block text-sm font-normal text-ink-muted">{to.category_label}</span></dd></div>
            <div className="flex items-baseline justify-between gap-4 px-4 py-3"><dt className="text-ink-muted">Currency</dt><dd className="text-right font-semibold text-ink">Tunisian dinar (DT)</dd></div>
            <div className="flex items-baseline justify-between gap-4 px-4 py-3"><dt className="text-ink-muted">Fee</dt><dd className="text-right font-semibold text-ink">No fee (0 DT)</dd></div>
            <div className="flex items-baseline justify-between gap-4 bg-[#f5f2e2] px-4 py-3"><dt className="font-bold text-ink">Total taken from your wallet</dt><dd><Amount millimes={millimes} full className="font-extrabold text-ink" /></dd></div>
            <div className="flex items-baseline justify-between gap-4 px-4 py-3"><dt className="text-ink-muted">You will have left</dt><dd><Amount millimes={spendable - millimes} full className="font-semibold text-ink" /></dd></div>
            {reference && <div className="flex items-baseline justify-between gap-4 px-4 py-3"><dt className="text-ink-muted">Reference</dt><dd className="break-all text-right">{reference}</dd></div>}
          </dl>
          <Notice tone="amber" icon="info"><span className="font-bold">Simulated payment.</span> This is a demo: no real money moves. Check the name before you confirm.</Notice>
          <div ref={errorRef} tabIndex={-1} className="focus:outline-none"><ErrorBox error={error} onRetry={error ? confirm : undefined} /></div>
          <div className="sticky bottom-[calc(4.25rem+env(safe-area-inset-bottom))] z-20 -mx-4 flex gap-2 border-t border-line bg-ivory/95 px-4 py-3 backdrop-blur-sm sm:static sm:mx-0 sm:border-0 sm:bg-transparent sm:p-0">
            <Button variant="secondary" disabled={busy} onClick={() => setStep(1)}>Edit</Button>
            <Button variant="cta" size="lg" disabled={busy} onClick={confirm} className="flex-1 sm:flex-none">
              {busy ? "Sending…" : <>Confirm and send {money(millimes)}</>}
            </Button>
          </div>
        </div>
      )}
    </section>
  );
}

/* ------------------------------------------------------------------ receive */

function Receive() {
  const [amount, setAmount] = useState("");
  const [copied, setCopied] = useState(false);
  const millimes = parseDt(amount);
  const info = useApi<{ public_id: string; display_name: string; how_it_works: string; label: string; requested_amount_millimes: number | null }>(
    `/wallet/receive-info${millimes ? `?amount_millimes=${millimes}` : ""}`);
  async function copy(id: string) {
    try { await navigator.clipboard.writeText(id); setCopied(true); setTimeout(() => setCopied(false), 2500); } catch { setCopied(false); }
  }
  return (
    <section aria-labelledby="receive-title" className="flex flex-col gap-4">
      <h2 id="receive-title" className="text-xl font-extrabold text-navy">Receive money</h2>
      <ErrorBox error={info.error} onRetry={info.reload} />
      {info.loading && !info.data && <Loading />}
      {info.data && (
        <>
          <div className="rounded-2xl bg-navy p-5 text-ivory">
            <p className="text-[0.9375rem] text-[#d9e1ee]">Give people this Inclusion ID</p>
            <p className="amount mt-1 break-all text-[1.75rem] font-extrabold tracking-[0.02em]">{info.data.public_id}</p>
            <p className="text-[0.9375rem] text-[#d9e1ee]">{displayName(info.data.display_name)}</p>
            <button type="button" onClick={() => copy(info.data!.public_id)} className="mt-3 inline-flex min-h-11 items-center gap-2 rounded-xl border border-white/35 px-4 font-bold hover:bg-white/10">
              <Icon name={copied ? "check" : "file"} size={18} />{copied ? "Copied" : "Copy ID"}
            </button>
            <span className="sr-only" aria-live="polite">{copied ? "Inclusion ID copied" : ""}</span>
          </div>
          <Field label="Ask for an amount (optional, DT)" hint="The person paying sees the amount you ask for.">
            <input inputMode="decimal" className={`${inputCls} amount max-w-48`} value={amount} onChange={(e) => setAmount(e.target.value)} />
          </Field>
          {info.data.requested_amount_millimes && <p className="text-[0.9375rem]">Asking for <span className="amount font-bold">{money(info.data.requested_amount_millimes)}</span> to {displayName(info.data.display_name)}.</p>}
          <p className="text-[0.9375rem] text-ink-muted">{info.data.how_it_works}</p>
          <Notice tone="amber" icon="info">{info.data.label}</Notice>
        </>
      )}
    </section>
  );
}

/* ------------------------------------------------------------------ history */

function History({ tick }: { tick: number }) {
  const h = useApi<{ total: number; items: Receipt[] }>(`/wallet/transfers?limit=50&t=${tick}`);
  const [open, setOpen] = useState<{ receipt: Receipt; mission_progress: MissionProgress[] } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [refund, setRefund] = useState("");
  const [refundError, setRefundError] = useState<string | null>(null);
  const [done, setDone] = useState<string | null>(null);
  const detailRef = useRef<HTMLHeadingElement>(null);

  async function show(id: number) {
    setError(null); setDone(null); setRefundError(null);
    try {
      setOpen(await api(`/wallet/transfers/${id}`));
      setTimeout(() => detailRef.current?.focus(), 0);
    } catch (e) { setError((e as Error).message); }
  }
  async function doRefund() {
    const m = parseDt(refund);
    if (!open) return;
    const left = open.receipt.amount_millimes - open.receipt.reversed_amount_millimes;
    if (!m) { setRefundError("Enter the amount to give back, for example 10."); return; }
    if (m > left) { setRefundError(`You can refund at most ${money(left)} for this payment.`); return; }
    setRefundError(null);
    try {
      await postIdem(`/wallet/transfers/${open.receipt.id}/refund`, { amount_millimes: m });
      setRefund("");
      setDone(`Refunded ${money(m)} to ${displayName(open.receipt.counterparty_name)}.`);
      const id = open.receipt.id;
      setOpen(await api(`/wallet/transfers/${id}`));
      h.reload();
    } catch (e) { setRefundError((e as Error).message); }
  }
  const items = h.data?.items ?? [];
  return (
    <section aria-labelledby="history-title" className="flex flex-col gap-4">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 id="history-title" className="text-xl font-extrabold text-navy">Recent wallet payments</h2>
        <Link href="/merchant/records" className="inline-flex min-h-9 items-center gap-1 text-[0.9375rem] font-bold text-teal-ink">Full history<Icon name="chevronRight" size={16} strokeWidth={2} /></Link>
      </div>
      <ErrorBox error={h.error ?? error} onRetry={h.reload} />
      {h.loading && !h.data && <Loading label="Loading payments" />}
      {h.data && items.length === 0 && <EmptyState icon="send" title="No payments yet">Payments you send and receive appear here, each with a receipt.</EmptyState>}
      <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)] lg:items-start">
        {items.length > 0 && (
          <ul className="divide-y divide-line overflow-hidden rounded-2xl border border-line bg-paper">
            {items.map((t) => (
              <li key={t.id}>
                <button type="button" onClick={() => show(t.id)} aria-expanded={open?.receipt.id === t.id}
                  className={`flex min-h-14 w-full items-center gap-3 px-4 py-3 text-left transition-colors duration-150 hover:bg-[#f5f2e2] ${open?.receipt.id === t.id ? "bg-[#f5f2e2]" : ""}`}>
                  <span className={`grid h-9 w-9 shrink-0 place-items-center rounded-full ${t.direction === "out" ? "bg-slate-100 text-navy" : "bg-success-soft text-success"}`}>
                    <Icon name={t.direction === "out" ? "send" : "receive"} size={18} />
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className="block truncate font-semibold text-ink">{t.direction === "out" ? "To " : "From "}{displayName(t.counterparty_name)}</span>
                    <span className="block text-sm text-ink-muted">{formatDate(t.date)} · {t.classification_label}</span>
                  </span>
                  <Amount millimes={t.amount_millimes} signed={t.direction === "out" ? "out" : "in"} className={`font-bold ${t.direction === "out" ? "text-ink" : "text-success"}`} />
                </button>
              </li>
            ))}
          </ul>
        )}
        {open && (
          <div className="settle-in flex flex-col gap-3 rounded-2xl border border-line bg-paper p-4 lg:sticky lg:top-6">
            <div className="flex items-start justify-between gap-2">
              <h3 ref={detailRef} tabIndex={-1} className="text-lg font-bold text-navy focus:outline-none">
                {open.receipt.direction === "out" ? "Paid to " : "Received from "}{displayName(open.receipt.counterparty_name)}
              </h3>
              {open.receipt.kind === "reversal" && <Badge tone="gray" icon="repeat">Refund</Badge>}
            </div>
            <ReceiptDetails r={open.receipt} />
            <h4 className="mt-1 font-bold text-navy">Missions</h4>
            <MissionOutcome items={open.mission_progress} />
            {open.receipt.direction === "in" && open.receipt.kind === "payment" && open.receipt.reversed_amount_millimes < open.receipt.amount_millimes && (
              <form noValidate onSubmit={(e) => { e.preventDefault(); doRefund(); }} className="mt-1 flex flex-wrap items-end gap-2 border-t border-line pt-3">
                <div className="w-40"><Field label="Refund this customer (DT)" error={refundError}><input inputMode="decimal" className={`${inputCls} amount`} value={refund} aria-invalid={refundError ? true : undefined} onChange={(e) => { setRefund(e.target.value); setRefundError(null); }} /></Field></div>
                <Button type="submit" variant="secondary">Refund</Button>
              </form>
            )}
            {done && <p role="status" className="flex items-center gap-1.5 font-semibold text-success"><Icon name="check" size={18} />{done}</p>}
          </div>
        )}
      </div>
    </section>
  );
}

/* ------------------------------------------------------------------ page */

function Pay() {
  const wallet = useApi<Wallet>("/wallet/me");
  const [tab, setTab] = useState<Tab>("send");
  const [tick, setTick] = useState(0);

  useEffect(() => {
    const fromHash = () => {
      const h = window.location.hash.replace("#", "");
      if (h === "receive" || h === "recent" || h === "send") setTab(h);
      else if (h === "history") setTab("recent");
    };
    fromHash();
    window.addEventListener("hashchange", fromHash);
    return () => window.removeEventListener("hashchange", fromHash);
  }, []);

  function select(t: Tab) {
    setTab(t);
    window.history.replaceState(null, "", t === "send" ? window.location.pathname : `#${t}`);
  }
  function onKey(e: KeyboardEvent, i: number) {
    if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
    const next = TABS[(i + (e.key === "ArrowRight" ? 1 : TABS.length - 1)) % TABS.length].id;
    select(next);
    document.getElementById(`tab-${next}`)?.focus();
  }

  return (
    <div className="mx-auto flex max-w-5xl flex-col gap-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <h1 className="text-[1.75rem] font-extrabold leading-tight tracking-[-0.02em] text-navy sm:text-[2rem]">Pay</h1>
        {wallet.data && <p className="text-[0.9375rem] text-ink-muted">You can spend <Amount millimes={wallet.data.spendable_millimes} className="text-lg font-extrabold text-navy" /></p>}
      </div>
      <ErrorBox error={wallet.error} onRetry={wallet.reload} />
      <div role="tablist" aria-label="Pay" className="grid grid-cols-3 rounded-xl border border-line bg-[#f5f2e2] p-1 sm:inline-grid sm:w-auto sm:self-start">
        {TABS.map((t, i) => (
          <button key={t.id} id={`tab-${t.id}`} role="tab" type="button" aria-selected={tab === t.id} aria-controls={`panel-${t.id}`}
            tabIndex={tab === t.id ? 0 : -1} onClick={() => select(t.id)} onKeyDown={(e) => onKey(e, i)}
            className={`min-h-11 min-w-0 rounded-lg px-2 font-bold transition-colors duration-150 [overflow-wrap:anywhere] sm:px-5 ${tab === t.id ? "bg-paper text-navy shadow-[0_1px_3px_rgba(42,53,80,0.18)]" : "text-ink-muted hover:text-ink"}`}>
            {t.label}
          </button>
        ))}
      </div>
      <div role="tabpanel" id={`panel-${tab}`} aria-labelledby={`tab-${tab}`} className="max-w-2xl lg:max-w-none">
        {tab === "send" && (wallet.data
          ? <div className="max-w-2xl"><Send spendable={wallet.data.spendable_millimes} onSent={() => { wallet.reload(); setTick((x) => x + 1); }} /></div>
          : !wallet.error && <Loading label="Loading your wallet" />)}
        {tab === "receive" && <div className="max-w-2xl"><Receive /></div>}
        {tab === "recent" && <History tick={tick} />}
      </div>
      <p className="text-sm text-ink-muted">Amounts are shown as <span className="amount">{tnd(25500)}</span> = 25 dinars and 500 millimes.</p>
    </div>
  );
}

export default function PayPage() {
  return <Shell role="merchant" active="/merchant/pay">{() => <Pay />}</Shell>;
}
