"use client";

// One record (D40): what it was, its payment state, where it comes from, its verification status in words,
// the original document, and a way to ask for a correction. /merchant/records/item#<event id>.
// Verification is never shown as a percentage; reading a document is not proof that it is genuine.

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { amountText, statusText } from "@/components/History";
import { Icon, type IconName } from "@/components/Icon";
import { Shell } from "@/components/Shell";
import { Amount, Button, ButtonLink, ErrorBox, Field, Loading, Notice, inputCls, useApi } from "@/components/ui";
import { api, ApiError, openDocument } from "@/lib/api";
import { formatDate, money } from "@/lib/format";
import { itemIcon, useHashNumber, type HistoryDetail } from "@/lib/records";

const VERIFY: Record<string, { icon: IconName; cls: string }> = {
  verified_partner: { icon: "shield", cls: "border-success-line bg-success-soft text-success" },
  verified_app: { icon: "shield", cls: "border-success-line bg-success-soft text-success" },
  recorded: { icon: "check", cls: "border-line bg-paper text-navy" },
  awaiting: { icon: "clock", cls: "border-line bg-paper text-navy" },
  needs_info: { icon: "alert", cls: "border-amber-300 bg-amber-50 text-amber-900" },
  not_counted: { icon: "x", cls: "border-line bg-paper text-ink-muted" },
};

function Correction({ id, requested, onDone }: { id: number; requested: boolean; onDone: () => void }) {
  const [text, setText] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [sent, setSent] = useState(false);
  const sentRef = useRef<HTMLParagraphElement>(null);
  useEffect(() => { if (sent) sentRef.current?.focus(); }, [sent]);
  if (requested || sent) {
    return (
      <p ref={sentRef} tabIndex={-1} role="status" className="flex items-start gap-2 rounded-xl border border-line bg-paper p-3 text-[0.9375rem] text-ink focus:outline-none">
        <Icon name="clock" size={18} className="mt-0.5 text-teal-ink" />You asked for a correction. A reviewer will check it. Nothing changes until then.
      </p>
    );
  }
  async function send() {
    if (text.trim().length < 3) { setErr("Tell us in a few words what is wrong."); return; }
    setBusy(true); setErr(null);
    try {
      await api(`/history/${id}/correction`, { method: "POST", json: { message: text.trim() } });
      setSent(true);
      onDone();
    } catch (e) {
      setErr(e instanceof ApiError && e.status === 409 ? "You already asked for a correction of this record." : "We could not send your request. Try again.");
    } finally { setBusy(false); }
  }
  return (
    <details className="group rounded-2xl border border-line bg-paper">
      <summary className="flex min-h-14 items-center gap-3 px-4"><Icon name="pencil" size={19} className="text-teal-ink" /><span className="flex-1 font-bold text-ink">Something wrong?</span><Icon name="chevronDown" size={18} className="text-ink-muted transition-transform duration-150 group-open:rotate-180" /></summary>
      <form noValidate onSubmit={(e) => { e.preventDefault(); send(); }} className="flex flex-col gap-3 border-t border-line p-4">
        <p className="text-[0.9375rem] text-ink-muted">Saved records are not changed directly. Tell us what is wrong and a reviewer will check it against the original.</p>
        <Field label="What is wrong?" error={err}>
          <textarea name="correction" rows={3} maxLength={300} className={`${inputCls} w-full py-2`} aria-invalid={!!err}
            placeholder="For example, the amount should be 150 DT." value={text} onChange={(e) => setText(e.target.value)} />
        </Field>
        <div><Button type="submit" variant="primary" disabled={busy}>{busy ? "Sending…" : "Ask for a correction"}</Button></div>
      </form>
    </details>
  );
}

function Detail({ id }: { id: number }) {
  const { data, error, reload } = useApi<HistoryDetail>(`/history/${id}`);
  const [docError, setDocError] = useState<string | null>(null);
  if (error) return <ErrorBox error={/not found/i.test(error) ? "We could not find this record." : "We could not load this record."} onRetry={reload} />;
  if (!data) return <Loading label="Loading the record" />;
  const it = data.item;
  const v = VERIFY[data.verification.code] ?? VERIFY.recorded;
  const status = statusText(it);
  const docs = data.sources.filter((s) => s.document);

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-12 lg:gap-8">
      <div className="flex min-w-0 flex-col gap-5 lg:col-span-7">
        <header className="flex items-start gap-3">
          <span className="grid h-12 w-12 shrink-0 place-items-center rounded-full bg-slate-100 text-navy"><Icon name={itemIcon(it)} size={22} /></span>
          <div className="min-w-0">
            <h1 className="text-[1.75rem] font-extrabold leading-tight tracking-[-0.02em] text-navy">{it.counterparty ?? it.title}</h1>
            <p className="text-base text-ink-muted">{it.counterparty ? `${it.title} · ` : ""}{formatDate(it.date)}</p>
          </div>
        </header>
        <div>
          <p className={`amount text-[2.5rem] font-extrabold leading-none tracking-[-0.03em] ${it.direction === "in" ? "text-success" : "text-navy"}`}>{amountText(it)}</p>
          <p className="mt-1 text-[0.9375rem] text-ink-muted">
            {it.direction === "in" ? "Money in" : it.direction === "out" ? "Money out" : it.type === "invoice" ? "A bill: money is counted when it is paid" : it.type === "savings" ? "Savings" : "Recorded, no money moved yet"}
          </p>
          {status && <p className={`mt-2 inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-[0.9375rem] font-bold ${it.status?.tone === "attention" ? "bg-amber-50 text-amber-900" : it.status?.tone === "good" ? "bg-success-soft text-success" : "bg-slate-100 text-ink"}`}>
            <Icon name={it.status?.tone === "attention" ? "alert" : it.status?.tone === "good" ? "check" : "clock"} size={16} strokeWidth={2} />{status}</p>}
        </div>

        {data.payment && (
          <section aria-labelledby="pay-title" className="rounded-2xl border border-line bg-paper p-4 sm:p-5">
            <h2 id="pay-title" className="text-lg font-bold text-navy">Payment</h2>
            <dl className="mt-2 grid grid-cols-3 gap-3">
              <div><dt className="text-sm text-ink-muted">Bill total</dt><dd><Amount millimes={data.payment.total_millimes} className="font-bold text-ink" /></dd></div>
              <div><dt className="text-sm text-ink-muted">Paid</dt><dd><Amount millimes={data.payment.paid_millimes} className="font-bold text-ink" /></dd></div>
              <div><dt className="text-sm text-ink-muted">Still to pay</dt><dd><Amount millimes={data.payment.outstanding_millimes} className="font-bold text-ink" /></dd></div>
            </dl>
            {data.payment.due_date && <p className="mt-2 text-[0.9375rem] text-ink-muted">Due {formatDate(data.payment.due_date)}</p>}
            {data.payment.payments.length > 0 && (
              <ul className="mt-3 divide-y divide-line border-t border-line">
                {data.payment.payments.map((p) => (
                  <li key={p.event_id}><Link href={`/merchant/records/item#${p.event_id}`} className="flex min-h-11 items-center justify-between gap-2 py-2 text-[0.9375rem] no-underline">
                    <span className="text-ink">Paid on {formatDate(p.date)}</span><span className="flex items-center gap-1"><Amount millimes={p.amount_millimes} signed="out" className="font-bold text-ink" /><Icon name="chevronRight" size={16} className="text-ink-muted" /></span>
                  </Link></li>
                ))}
              </ul>
            )}
          </section>
        )}

        {data.payout && (
          <section aria-labelledby="payout-title" className="rounded-2xl border border-line bg-paper p-4 sm:p-5">
            <h2 id="payout-title" className="text-lg font-bold text-navy">What this payout covers</h2>
            <dl className="mt-2 flex flex-col divide-y divide-line text-[0.9375rem]">
              <div className="flex justify-between gap-3 py-2"><dt>Parcels delivered ({data.payout.delivered} of {data.payout.parcels})</dt><dd><Amount millimes={data.payout.sales_millimes} className="font-semibold" /></dd></div>
              {data.payout.fees_millimes > 0 && <div className="flex justify-between gap-3 py-2"><dt>Delivery fees taken off</dt><dd><Amount millimes={data.payout.fees_millimes} signed="out" className="font-semibold" /></dd></div>}
              {data.payout.refunds_millimes > 0 && <div className="flex justify-between gap-3 py-2"><dt>Refunds to customers</dt><dd><Amount millimes={data.payout.refunds_millimes} signed="out" className="font-semibold" /></dd></div>}
              <div className="flex justify-between gap-3 py-2 font-bold"><dt>You received</dt><dd><Amount millimes={data.payout.net_millimes} /></dd></div>
            </dl>
            {data.payout.returned > 0 && <p className="mt-1 text-sm text-ink-muted">{data.payout.returned} parcel{data.payout.returned > 1 ? "s were" : " was"} returned, so no money for {data.payout.returned > 1 ? "them" : "it"}.</p>}
          </section>
        )}

        {data.facts.length > 0 && (
          <section aria-labelledby="facts-title">
            <h2 id="facts-title" className="mb-2 text-lg font-bold text-navy">Details</h2>
            <dl className="divide-y divide-line overflow-hidden rounded-2xl border border-line bg-paper">
              {data.facts.map((f) => (
                <div key={f.label} className="flex flex-wrap justify-between gap-x-4 gap-y-0.5 px-4 py-3">
                  <dt className="text-[0.9375rem] text-ink-muted">{f.label}</dt>
                  <dd className="min-w-0 break-words text-right font-semibold text-ink">{f.kind === "date" ? formatDate(f.value) : f.kind === "money" ? money(Number(f.value)) : f.value}</dd>
                </div>
              ))}
            </dl>
          </section>
        )}
        {data.related.length > 0 && (
          <ul className="flex flex-col gap-2">
            {data.related.map((r) => (
              <li key={r.event_id}><Link href={`/merchant/records/item#${r.event_id}`} className="flex min-h-12 items-center gap-3 rounded-xl border border-line bg-paper px-4 no-underline">
                <Icon name="file" size={18} className="text-teal-ink" /><span className="flex-1 font-semibold text-ink">{r.title}</span><Amount millimes={r.amount_millimes} className="text-ink" /><Icon name="chevronRight" size={16} className="text-ink-muted" />
              </Link></li>
            ))}
          </ul>
        )}
      </div>

      <div className="flex min-w-0 flex-col gap-5 lg:col-span-5">
        <section aria-labelledby="verify-title" className={`rounded-2xl border p-4 sm:p-5 ${v.cls}`}>
          <h2 id="verify-title" className="flex items-center gap-2 text-lg font-bold"><Icon name={v.icon} size={20} strokeWidth={2} />{data.verification.label}</h2>
          <p className="mt-1 text-[0.9375rem] text-ink">{data.verification.explanation}</p>
          {data.checks.filter((c) => !c.is_correction_request).length > 0 && (
            <div className="mt-3 border-t border-black/10 pt-3">
              <ul className="flex flex-col gap-1 text-[0.9375rem] text-ink">{data.checks.filter((c) => !c.is_correction_request).map((c) => <li key={c.id}><b>{c.title}.</b> {c.explanation}</li>)}</ul>
              <ButtonLink href="/merchant/reviews" variant="primary" size="sm" className="mt-2">Open Records to check</ButtonLink>
            </div>
          )}
        </section>

        <section aria-labelledby="src-title">
          <h2 id="src-title" className="mb-2 text-lg font-bold text-navy">Where this comes from</h2>
          <ul className="divide-y divide-line overflow-hidden rounded-2xl border border-line bg-paper">
            {data.sources.map((s, i) => (
              <li key={i} className="flex flex-wrap items-center gap-x-3 gap-y-1 px-4 py-3">
                <span className="min-w-0 flex-1">
                  <span className="block font-semibold text-ink">{s.label}{s.simulated ? " (simulated)" : ""}</span>
                  <span className="block text-sm text-ink-muted">{s.role}{s.document ? ` · ${s.document.filename} · added ${formatDate(s.document.uploaded_at)}` : ""}</span>
                </span>
                {s.document && (
                  <Button variant="secondary" size="sm" onClick={() => { setDocError(null); openDocument(s.document!.id, s.document!.filename).catch(() => setDocError("We could not open the original file.")); }}>
                    <Icon name="eye" size={16} />Open original
                  </Button>
                )}
              </li>
            ))}
          </ul>
          <ErrorBox error={docError} />
          {data.sources.length > 1 && <p className="mt-2 text-sm text-ink-muted">Several sources describe this same record. It is counted once.</p>}
          {docs.length === 0 && data.sources.length > 0 && <p className="mt-2 text-sm text-ink-muted">No uploaded file is attached to this record.</p>}
        </section>

        {data.can_request_correction && <Correction id={id} requested={data.correction_requested} onDone={reload} />}
        <Link href={`/merchant/transactions#${id}`} className="inline-flex min-h-10 items-center gap-1 text-[0.9375rem] font-bold text-teal-ink">Technical details for advisers<Icon name="chevronRight" size={16} /></Link>
      </div>
    </div>
  );
}

function Page() {
  const id = useHashNumber();
  if (id === undefined) return <Loading />;
  if (id === null) return <Notice tone="amber">Choose a record in <Link href="/merchant/records" className="font-bold underline">History</Link>.</Notice>;
  return <Detail key={id} id={id} />;
}

export default function RecordPage() {
  return (
    <Shell role="merchant" active="/merchant/records" back={{ href: "/merchant/records", label: "History" }}>
      {() => <Page />}
    </Shell>
  );
}
