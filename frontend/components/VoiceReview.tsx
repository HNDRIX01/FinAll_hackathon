"use client";

// Review what was heard (Phase 3 voice, D44). One card per activity with plain questions for anything unclear.
// The server decides what still blocks an entry (codes translated here) and re-checks everything at
// confirmation. Unchecked entries stay in the recording for later; removing is explicit. Nothing is guessed.

import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { api, ApiError } from "@/lib/api";
import { formatDate, money, parseDt } from "@/lib/format";
import { t, type Locale } from "@/lib/i18n";
import { dtText } from "@/lib/records";
import { Icon } from "./Icon";
import { Button, ErrorBox, Field, inputCls } from "./ui";

type Block = { code: string; phrase?: string | null; amount_millimes?: number };
export type VEntry = {
  entry_id: string; status: "pending" | "confirmed" | "removed"; description: string; raw_amount_phrase: string | null;
  kind: string; direction: string; amount_millimes: number | null; paid_millimes: number | null;
  outstanding_millimes: number | null; event_date: string | null; date_suggested: boolean; payment_status: string;
  counterparty: string | null; model_questions: string[]; amount_confirmed: boolean; date_confirmed: boolean;
  link_obligation_id: number | null; batch_id: number | null; blocking: Block[]; notes: Block[];
  duplicates?: { event_id: number; title: string; date: string; amount_millimes: number }[];
  obligations?: { obligation_id: number; counterparty: string; reference: string; issued_date: string; outstanding_millimes: number }[];
};
export type VDraft = { id: number; status: string; capture_date: string; transcript: string | null; warnings: string[];
  entries: VEntry[]; pending: number; self_reported_note: string };

const KINDS = ["sale", "purchase", "expense", "supplier_payment", "customer_payment", "deposit", "loan", "transfer", "savings", "other"];
const STATUS_KINDS = ["sale", "purchase", "expense"];
const DIRECTION_KINDS = ["loan", "transfer", "other"];

type Form = { description: string; kind: string; direction: string; amount: string; paid: string; date: string; status: string;
  counterparty: string; amountOk: boolean; dateOk: boolean; link: string; include: boolean; remove: boolean; dupSkip: boolean };

function toForm(e: VEntry): Form {
  return { description: e.description, kind: e.kind, direction: e.direction, amount: dtText(e.amount_millimes),
    paid: e.payment_status === "partial" ? dtText(e.paid_millimes) : "", date: e.event_date ?? "", status: e.payment_status,
    counterparty: e.counterparty ?? "", amountOk: e.amount_confirmed, dateOk: e.date_confirmed,
    link: e.link_obligation_id ? String(e.link_obligation_id) : "", include: true, remove: false, dupSkip: false };
}

/** Hide a server question once the user has answered it in the form; the server re-checks at confirmation. */
function stillOpen(b: Block, f: Form, e: VEntry): boolean {
  const amount = parseDt(f.amount);
  switch (b.code) {
    case "kind_unknown": return !KINDS.includes(f.kind);
    case "direction_unknown": return !["in", "out"].includes(f.direction);
    case "amount_missing": return amount === null;
    case "amount_unit": return !f.amountOk && amount === e.amount_millimes;
    case "amount_doubt": return !f.amountOk && amount === e.amount_millimes;
    case "status_unknown": return !["paid", "unpaid", "partial"].includes(f.status);
    case "partial_incomplete":
    case "partial_mismatch": { const p = parseDt(f.paid); return f.status === "partial" && !(amount !== null && p !== null && p > 0 && p < amount); }
    case "date_unconfirmed": return !f.dateOk && f.date === e.event_date;
    case "date_missing": return !f.date;
    default: return true;
  }
}

function question(locale: Locale, b: Block): string {
  return t(locale, `q.${b.code}`, { phrase: b.phrase ?? "", amount: b.amount_millimes ? money(b.amount_millimes) : "" });
}

function edit(e: VEntry, f: Form) {
  const out: Record<string, unknown> = { entry_id: e.entry_id, description: f.description.trim() || e.description,
    counterparty: f.counterparty.trim() || null, amount_confirmed: f.amountOk, date_confirmed: f.dateOk };
  if (KINDS.includes(f.kind)) out.kind = f.kind;
  if (["in", "out"].includes(f.direction)) out.direction = f.direction;
  const amount = parseDt(f.amount);
  if (amount !== null) out.amount_millimes = amount;
  if (["paid", "unpaid", "partial", "not_applicable"].includes(f.status) && (STATUS_KINDS.includes(f.kind) || f.status === "not_applicable")) out.payment_status = f.status;
  if (f.status === "partial") {
    const p = parseDt(f.paid);
    if (p !== null) out.paid_millimes = p;
    if (p !== null && amount !== null && p < amount) out.outstanding_millimes = amount - p;
  }
  if (f.date) out.event_date = f.date;
  if (f.link) out.link_obligation_id = Number(f.link);
  return out;
}

const storeKey = (id: number) => `inclusion.voice-draft.${id}`;

function Card({ e, f, set, locale, capture }: { e: VEntry; f: Form; set: (p: Partial<Form>) => void; locale: Locale; capture: string }) {
  if (e.status !== "pending") {
    return (
      <li className="flex items-center gap-3 rounded-2xl border border-dashed border-slate-300 px-4 py-3 text-[0.9375rem] text-ink-muted">
        <Icon name={e.status === "confirmed" ? "check" : "x"} size={18} className={e.status === "confirmed" ? "text-success" : ""} />
        <span className="min-w-0 flex-1 truncate">{e.description}</span>
        <span className="font-semibold">{t(locale, e.status === "confirmed" ? "review.saved" : "review.removed")}</span>
      </li>
    );
  }
  const open = e.blocking.filter((b) => stillOpen(b, f, e));
  const amount = parseDt(f.amount);
  const paid = parseDt(f.paid);
  const off = !f.include || f.remove || f.dupSkip;
  const id = (k: string) => `${e.entry_id}-${k}`;
  return (
    <li className={`rounded-2xl border bg-paper p-4 sm:p-5 ${off ? "border-dashed border-slate-300 opacity-80" : open.length ? "border-amber-300" : "border-line"}`}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <label className="flex min-h-11 items-center gap-2 font-bold text-navy">
          <input type="checkbox" checked={f.include && !f.remove && !f.dupSkip} disabled={f.remove || f.dupSkip}
            onChange={(ev) => set({ include: ev.target.checked })} />
          {t(locale, "review.include")}
        </label>
        <button type="button" onClick={() => set({ remove: !f.remove })} className="inline-flex min-h-10 items-center gap-1 px-1 text-[0.9375rem] font-bold text-red-700 underline">
          {f.remove ? t(locale, "review.undo") : t(locale, "review.remove")}
        </button>
      </div>
      {f.remove ? <p className="mt-1 text-[0.9375rem] text-ink-muted">{t(locale, "review.removed")}: {e.description}</p> : (
        <div className="mt-2 flex flex-col gap-4">
          {open.length > 0 && (
            <ul className="flex flex-col gap-1 rounded-xl bg-amber-50 p-3 text-[0.9375rem] text-ink" aria-label={t(locale, "review.check")}>
              {open.map((b) => <li key={b.code} className="flex items-start gap-2"><Icon name="alert" size={16} className="mt-1 shrink-0 text-amber-800" />{question(locale, b)}</li>)}
            </ul>
          )}
          {e.model_questions.length > 0 && (
            <p className="text-sm text-ink-muted"><span className="font-semibold">{t(locale, "review.model_q")}:</span> {e.model_questions.join(" · ")}</p>
          )}
          <Field label={t(locale, "review.what")}>
            <input id={id("desc")} className={`${inputCls} w-full`} value={f.description} maxLength={200} onChange={(ev) => set({ description: ev.target.value })} />
          </Field>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <Field label={t(locale, "review.amount")}>
              <span className="relative block">
                <input id={id("amount")} inputMode="decimal" autoComplete="off" className={`${inputCls} amount w-full pe-12 text-lg font-bold`}
                  aria-invalid={open.some((b) => b.code.startsWith("amount"))} value={f.amount} onChange={(ev) => set({ amount: ev.target.value })} />
                <span aria-hidden className="pointer-events-none absolute end-3 top-1/2 -translate-y-1/2 font-bold text-ink-muted">DT</span>
              </span>
            </Field>
            <Field label={t(locale, "review.kind")}>
              <select className={`${inputCls} w-full`} value={KINDS.includes(f.kind) ? f.kind : ""} aria-invalid={!KINDS.includes(f.kind)}
                onChange={(ev) => set({ kind: ev.target.value })}>
                {!KINDS.includes(f.kind) && <option value="">{t(locale, "kind.unknown")}</option>}
                {KINDS.map((k) => <option key={k} value={k}>{t(locale, `kind.${k}`)}</option>)}
              </select>
            </Field>
          </div>
          {e.blocking.some((b) => b.code === "amount_unit") && amount === e.amount_millimes && (
            <label className="flex min-h-11 items-center gap-2 text-[0.9375rem] font-semibold text-ink">
              <input type="checkbox" checked={f.amountOk} onChange={(ev) => set({ amountOk: ev.target.checked })} />
              {t(locale, "q.amount_unit_yes", { amount: e.amount_millimes ? money(e.amount_millimes) : "" })}
            </label>
          )}
          {DIRECTION_KINDS.includes(f.kind) && (
            <fieldset>
              <legend className="mb-1.5 text-[0.9375rem] font-bold text-ink">{t(locale, "review.direction")}</legend>
              <div className="flex flex-wrap gap-2">
                {["in", "out"].map((d) => (
                  <label key={d} className={`flex min-h-11 cursor-pointer items-center gap-2 rounded-xl border px-3 ${f.direction === d ? "border-navy bg-[#eef1f7]" : "border-slate-300"}`}>
                    <input type="radio" name={id("dir")} checked={f.direction === d} onChange={() => set({ direction: d })} />{t(locale, `review.${d}`)}
                  </label>
                ))}
              </div>
            </fieldset>
          )}
          {STATUS_KINDS.includes(f.kind) && (
            <fieldset>
              <legend className="mb-1.5 text-[0.9375rem] font-bold text-ink">{t(locale, "review.status")}</legend>
              <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
                {["paid", "unpaid", "partial"].map((s) => (
                  <label key={s} className={`flex min-h-11 cursor-pointer items-center gap-2 rounded-xl border px-3 text-[0.9375rem] font-semibold ${f.status === s ? "border-navy bg-[#eef1f7] text-navy" : "border-slate-300 text-ink"}`}>
                    <input type="radio" name={id("status")} checked={f.status === s} onChange={() => set({ status: s })} />{t(locale, `review.${s}`)}
                  </label>
                ))}
              </div>
            </fieldset>
          )}
          {f.status === "partial" && STATUS_KINDS.includes(f.kind) && (
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 sm:items-end">
              <Field label={t(locale, "review.paid_amount")}>
                <input inputMode="decimal" autoComplete="off" className={`${inputCls} amount w-full`} value={f.paid} onChange={(ev) => set({ paid: ev.target.value })} />
              </Field>
              {amount !== null && paid !== null && paid > 0 && paid < amount && (
                <p className="rounded-xl bg-amber-50 px-3 py-2 text-[0.9375rem]">{t(locale, "review.left", { amount: money(amount - paid) })}</p>
              )}
            </div>
          )}
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 sm:items-end">
            <Field label={t(locale, "review.date")}>
              <input type="date" className={`${inputCls} w-full`} max={capture} value={f.date} onChange={(ev) => set({ date: ev.target.value })} />
            </Field>
            {e.date_suggested && f.date === e.event_date && (
              <label className="flex min-h-11 items-center gap-2 text-[0.9375rem] font-semibold text-ink">
                <input type="checkbox" checked={f.dateOk} onChange={(ev) => set({ dateOk: ev.target.checked })} />
                {t(locale, "review.date_today", { date: formatDate(e.event_date) })}
              </label>
            )}
          </div>
          {e.kind === "supplier_payment" && f.kind === "supplier_payment" && (e.obligations ?? []).length > 0 && (
            <Field label={t(locale, "review.bill")}>
              <select className={`${inputCls} w-full`} value={f.link} onChange={(ev) => set({ link: ev.target.value })}>
                <option value="">{t(locale, "review.bill_none")}</option>
                {(e.obligations ?? []).map((o) => <option key={o.obligation_id} value={o.obligation_id}>{o.counterparty} · {o.reference} · {money(o.outstanding_millimes)}</option>)}
              </select>
            </Field>
          )}
          {(e.duplicates ?? []).length > 0 && (
            <div className="rounded-xl border border-line p-3 text-[0.9375rem]">
              <p className="font-semibold text-ink">{t(locale, "review.dup")}</p>
              <ul className="mt-1 text-ink-muted">{(e.duplicates ?? []).map((d) => <li key={d.event_id}>{d.title} · {formatDate(d.date)} · <span className="amount">{money(d.amount_millimes)}</span></li>)}</ul>
              <label className="mt-1 flex min-h-11 items-center gap-2 font-semibold text-ink">
                <input type="checkbox" checked={f.dupSkip} onChange={(ev) => set({ dupSkip: ev.target.checked })} />{t(locale, "review.dup_skip")}
              </label>
            </div>
          )}
          <details className="group">
            <summary className="inline-flex min-h-10 items-center gap-1 font-bold text-teal-ink">{t(locale, "review.more")}<Icon name="chevronDown" size={16} className="transition-transform duration-150 group-open:rotate-180" /></summary>
            <div className="mt-2"><Field label={t(locale, "review.who")}><input className={`${inputCls} w-full`} maxLength={120} value={f.counterparty} onChange={(ev) => set({ counterparty: ev.target.value })} /></Field></div>
          </details>
        </div>
      )}
    </li>
  );
}

export function VoiceReview({ initial, locale }: { initial: VDraft; locale: Locale }) {
  const router = useRouter();
  const [draft, setDraft] = useState(initial);
  const [forms, setForms] = useState<Record<string, Form>>(() => {
    const fresh = Object.fromEntries(initial.entries.map((e) => [e.entry_id, toForm(e)]));
    try {
      const saved = JSON.parse(window.sessionStorage.getItem(storeKey(initial.id)) ?? "null") as Record<string, Form> | null;
      if (saved) for (const k of Object.keys(fresh)) if (saved[k]) fresh[k] = saved[k];
    } catch { /* ignore */ }
    return fresh;
  });
  const [serverCodes, setServerCodes] = useState<Record<string, string[]>>({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const keyRef = useRef<string | null>(null);
  const errorRef = useRef<HTMLDivElement>(null);

  useEffect(() => { try { window.sessionStorage.setItem(storeKey(draft.id), JSON.stringify(forms)); } catch { /* full */ } }, [forms, draft.id]);
  useEffect(() => { if (error || notice) errorRef.current?.focus(); }, [error, notice]);

  const pending = draft.entries.filter((e) => e.status === "pending");
  const selected = pending.filter((e) => forms[e.entry_id]?.include && !forms[e.entry_id]?.remove && !forms[e.entry_id]?.dupSkip);
  const removed = pending.filter((e) => forms[e.entry_id]?.remove || forms[e.entry_id]?.dupSkip);

  async function confirm() {
    if (!selected.length && !removed.length) { setError(t(locale, "review.nothing_selected")); return; }
    setBusy(true); setError(null); setNotice(null);
    keyRef.current = keyRef.current ?? crypto.randomUUID();
    try {
      const out = await api<VDraft & { batch_id: number | null }>(`/voice/drafts/${draft.id}/confirm`, { method: "POST", json: {
        idempotency_key: keyRef.current, selected: selected.map((e) => e.entry_id), removed: removed.map((e) => e.entry_id),
        edits: pending.map((e) => edit(e, forms[e.entry_id])) } });
      keyRef.current = null;
      if (out.pending === 0) {
        try { window.sessionStorage.removeItem(storeKey(draft.id)); } catch { /* ignore */ }
        router.push(out.batch_id ? `/merchant/records#added-${out.batch_id}` : "/merchant/records");
        return;
      }
      setDraft(out);
      setServerCodes({});
      setNotice(t(locale, "review.left_count", { n: out.pending }));
    } catch (e) {
      if (e instanceof ApiError && e.code === "entries_incomplete") {
        const det = (e.details as { entries?: Record<string, string[]> } | undefined)?.entries ?? {};
        setServerCodes(det);
        setError(t(locale, "review.fix"));
        keyRef.current = null;
      } else if (e instanceof ApiError && e.status === 409) {
        setError(t(locale, "err.generic"));
      } else {
        setError(t(locale, e instanceof TypeError ? "err.network" : "err.generic"));
      }
    } finally {
      setBusy(false);
    }
  }
  async function deleteRecording() {
    setBusy(true);
    try {
      await api(`/voice/drafts/${draft.id}`, { method: "DELETE" });
      try { window.sessionStorage.removeItem(storeKey(draft.id)); } catch { /* ignore */ }
      router.push("/merchant/voice");
    } catch { setError(t(locale, "err.generic")); setBusy(false); }
  }

  const entries = draft.entries.map((e) => (serverCodes[e.entry_id]
    ? { ...e, blocking: [...e.blocking.filter((b) => serverCodes[e.entry_id].includes(b.code)),
      ...serverCodes[e.entry_id].filter((c) => !e.blocking.some((b) => b.code === c)).map((c) => ({ code: c }))] }
    : e));

  return (
    <div className="flex flex-col gap-5">
      <p className="flex items-start gap-2 text-[0.9375rem] text-ink-muted"><Icon name="info" size={18} className="mt-0.5 shrink-0 text-teal-ink" />{t(locale, "review.self_reported")}</p>
      {draft.transcript && (
        <details className="group rounded-2xl border border-line bg-paper">
          <summary className="flex min-h-12 items-center justify-between gap-2 px-4 font-bold text-teal-ink">{t(locale, "review.heard")}<Icon name="chevronDown" size={18} className="transition-transform duration-150 group-open:rotate-180" /></summary>
          <p dir="auto" className="border-t border-line p-4 text-base text-ink">{draft.transcript}</p>
        </details>
      )}
      <div ref={errorRef} tabIndex={-1} className="focus:outline-none">
        {error && <ErrorBox error={error} />}
        {notice && <p role="status" className="rounded-xl border border-success-line bg-success-soft p-3 font-semibold text-success">{notice}</p>}
      </div>
      {draft.entries.length === 0 ? (
        <div className="rounded-2xl border border-line bg-paper p-5">
          <p className="text-base font-bold text-ink">{t(locale, "review.none")}</p>
          {draft.warnings.length > 0 && <ul dir="auto" className="mt-2 list-disc ps-5 text-[0.9375rem] text-ink-muted">{draft.warnings.map((w) => <li key={w}>{w}</li>)}</ul>}
          <div className="mt-3 flex flex-wrap gap-2">
            <Button variant="primary" onClick={deleteRecording} disabled={busy}><Icon name="repeat" size={17} />{t(locale, "voice.rerecord")}</Button>
          </div>
        </div>
      ) : (
        <>
          {draft.warnings.length > 0 && <ul dir="auto" className="list-disc ps-5 text-sm text-ink-muted">{draft.warnings.map((w) => <li key={w}>{w}</li>)}</ul>}
          <ol className="flex flex-col gap-3">
            {entries.map((e) => <Card key={e.entry_id} e={e} f={forms[e.entry_id]} locale={locale} capture={draft.capture_date}
              set={(p) => setForms((all) => ({ ...all, [e.entry_id]: { ...all[e.entry_id], ...p } }))} />)}
          </ol>
          {pending.length > 0 && (
            <div className="sticky bottom-[calc(4.25rem+env(safe-area-inset-bottom))] z-20 -mx-4 flex flex-col gap-2 border-t border-line bg-ivory/95 px-4 py-3 backdrop-blur-sm sm:static sm:mx-0 sm:flex-row sm:items-center sm:border-0 sm:bg-transparent sm:p-0 lg:bottom-0">
              <Button variant="cta" size="lg" onClick={confirm} disabled={busy}>
                {busy ? "…" : <><Icon name="check" size={20} strokeWidth={2.2} />{t(locale, "review.confirm", { n: selected.length })}</>}
              </Button>
              <Button variant="quiet" onClick={deleteRecording} disabled={busy}>{t(locale, "review.delete")}</Button>
            </div>
          )}
        </>
      )}
    </div>
  );
}
