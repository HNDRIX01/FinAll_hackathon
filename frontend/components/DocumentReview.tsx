"use client";

// Review what was read from an upload (D36, D39). Plain questions for the detected document type, the
// important fields first and the rest behind "More details". Missing or uncertain values are marked next to
// the field. "Confirm and save" applies the user's corrections, then confirms once; the backend keeps every
// rule: corrections are audited and stay self-reported, confirmation never makes a record verified.

import { useRouter } from "next/navigation";
import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { api, ApiError, type ImportBatch, type ImportRow } from "@/lib/api";
import { formatDate, money, parseDt, tnd } from "@/lib/format";
import { clearDraft, dtText, loadDraft, saveDraft, DOC_TYPE_LABEL, SOURCE_KIND_LABEL } from "@/lib/records";
import { Icon } from "./Icon";
import { ImportReview } from "./ImportReview";
import { Button, ErrorBox, Field, Notice, inputCls } from "./ui";

type Vals = Record<string, string>;
type FieldSpec = { key: string; label: string; kind: "text" | "money" | "date"; hint?: string; required?: boolean };

const AMOUNT_WARNINGS = new Set(["llm_value_disagrees", "no_amount_text", "total_from_lines", "line_sum_mismatch",
  "paid_from_lines", "paid_from_balance", "balance_mismatch"]);
/** Extractor errors and warnings are keyed by document field; the form uses the row field. */
const ALIAS: Record<string, string[]> = {
  invoice_date: ["invoice_date", "document_date"], date: ["date", "document_date"],
  total_millimes: ["total_millimes"], amount_millimes: ["amount_millimes", "total_millimes"],
};

function problemFor(row: ImportRow | undefined, key: string): { text: string; level: "missing" | "check" } | null {
  if (!row) return null;
  const keys = ALIAS[key] ?? [key];
  const err = row.errors.find((e) => keys.includes(e.field) || (key === "amount_millimes" && e.field.endsWith("].amount")));
  if (err) {
    if (err.code === "missing") return { text: "We could not read this. Please fill it in.", level: "missing" };
    if (err.code === "future_date") return { text: "This date is in the future. Please check it.", level: "missing" };
    if (err.code === "invalid_date") return { text: "Please enter a valid date.", level: "missing" };
    if (err.code === "unclear_classification") return { text: "We could not tell if this is money in or out. Please choose.", level: "missing" };
    return { text: "Please check this value against your document.", level: "missing" };
  }
  const warn = row.warnings.find((w) => keys.includes(w.field));
  if (warn && AMOUNT_WARNINGS.has(warn.code)) return { text: "Please check this amount against your document.", level: "check" };
  if (warn && warn.code === "convention_applied") return { text: "We read this amount in the Tunisian format (250,000 = 250 DT). Please check it.", level: "check" };
  return null;
}

function toVal(v: unknown, kind: FieldSpec["kind"]): string {
  if (v === null || v === undefined) return "";
  if (kind === "money") return typeof v === "number" ? dtText(v) : "";
  return String(v);
}

function Input({ spec, value, onChange, problem, error }: { spec: FieldSpec; value: string; onChange: (v: string) => void;
  problem: ReturnType<typeof problemFor>; error?: string | null }) {
  const id = `f-${spec.key}`;
  const shown = error ?? (problem?.level === "missing" && !value ? problem.text : null);
  const hint = !shown ? (problem?.level === "check" ? problem.text : problem?.level === "missing" && value ? "You filled this in." : spec.hint) : undefined;
  const field = (
    <input id={id} name={spec.key} className={`${inputCls} w-full ${spec.kind === "money" ? "pr-12 text-lg font-bold" : ""} ${problem?.level === "check" && !error ? "border-amber-500" : ""}`}
      type={spec.kind === "date" ? "date" : "text"} inputMode={spec.kind === "money" ? "decimal" : undefined} autoComplete="off"
      aria-invalid={!!shown} value={value} onChange={(e) => onChange(e.target.value)} />
  );
  return (
    <Field label={spec.label} hint={hint} error={shown}>
      {spec.kind === "money" ? <span className="relative block">{field}<span aria-hidden className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 font-bold text-ink-muted">DT</span></span> : field}
    </Field>
  );
}

function More({ children, label = "More details" }: { children: ReactNode; label?: string }) {
  return (
    <details className="group rounded-xl border border-line">
      <summary className="flex min-h-12 items-center justify-between gap-2 px-4 font-bold text-teal-ink">{label}<Icon name="chevronDown" size={18} className="transition-transform duration-150 group-open:rotate-180" /></summary>
      <div className="flex flex-col gap-4 border-t border-line p-4">{children}</div>
    </details>
  );
}

/** Normalised value -> what gets sent: amounts in millimes, dates as YYYY-MM-DD, names trimmed. */
function outValue(kind: FieldSpec["kind"], v: string): string | number | null {
  if (kind === "money") return parseDt(v);
  return v.trim() || null;
}

type PayState = "paid" | "partial" | "unpaid";
type Draft = { vals: Record<number, Vals>; pay?: { status: PayState; date: string; amount: string }; excluded: number[] };

const INVOICE_MAIN: FieldSpec[] = [
  { key: "issuer_name", label: "Who is the supplier?", kind: "text", required: true },
  { key: "total_millimes", label: "How much is the invoice?", kind: "money", required: true },
  { key: "invoice_date", label: "When was it issued?", kind: "date", required: true },
];
const INVOICE_MORE: FieldSpec[] = [
  { key: "reference", label: "Invoice number", kind: "text" },
  { key: "due_date", label: "When must it be paid? (due date)", kind: "date" },
];
const RECEIPT_MAIN: FieldSpec[] = [
  { key: "issuer_name", label: "Where did you pay?", kind: "text", required: true },
  { key: "amount_millimes", label: "How much did you pay?", kind: "money", required: true },
  { key: "date", label: "When did you pay?", kind: "date", required: true },
];
const RECEIPT_MORE: FieldSpec[] = [
  { key: "description", label: "What was it for?", kind: "text" },
  { key: "reference", label: "Receipt number", kind: "text" },
];
const LEDGER_FIELDS: FieldSpec[] = [
  { key: "amount_millimes", label: "Amount", kind: "money", required: true },
  { key: "date", label: "Day", kind: "date", required: true },
  { key: "description", label: "What it was", kind: "text" },
];

export function DocumentReview({ batch, onReload }: { batch: ImportBatch; onReload: () => void }) {
  const router = useRouter();
  const h = batch.header ?? {};
  const rows = useMemo(() => batch.rows ?? [], [batch.rows]);
  const invoice = rows.find((r) => r.record_type === "document_invoice");
  const payment = rows.find((r) => r.record_type === "document_payment");
  const receipt = rows.find((r) => r.record_type === "document_expense");
  const lines = rows.filter((r) => r.record_type === "ledger_line");
  const docType: string = h.document_type ?? "unknown";

  const initial = (): Draft => {
    const vals: Record<number, Vals> = {};
    const specs = invoice ? [...INVOICE_MAIN, ...INVOICE_MORE] : receipt ? [...RECEIPT_MAIN, ...RECEIPT_MORE] : LEDGER_FIELDS;
    for (const r of [invoice, receipt, ...lines].filter(Boolean) as ImportRow[]) {
      vals[r.id] = Object.fromEntries(specs.map((s) => [s.key, toVal(r.normalized[s.key], s.kind)]));
      if (r.record_type === "ledger_line") vals[r.id].kind = toVal(r.normalized.kind, "text");
    }
    // A payment row whose amount is below the invoice total is a partial payment stated on the document (D41).
    const payRow = payment && payment.status !== "excluded" ? payment : undefined;
    const paidAmount = typeof payRow?.normalized.amount_millimes === "number" ? payRow.normalized.amount_millimes : null;
    const invTotal = typeof invoice?.normalized.total_millimes === "number" ? invoice.normalized.total_millimes : null;
    const extracted: PayState = payRow ? (paidAmount !== null && invTotal !== null && paidAmount < invTotal ? "partial" : "paid")
      : h.payment_status === "partial" ? "partial" : "unpaid";
    return {
      vals,
      pay: invoice ? { status: extracted, date: toVal(payment?.normalized.paid_date, "date"), amount: extracted === "partial" && paidAmount !== null ? dtText(paidAmount) : "" } : undefined,
      excluded: rows.filter((r) => r.status === "excluded").map((r) => r.id),
    };
  };
  // Unsaved corrections from an earlier visit (for example after going back) are restored once, per upload.
  const [start] = useState(() => {
    const fresh = initial();
    const saved = typeof window === "undefined" ? null : loadDraft<Draft>(batch.id);
    return saved && JSON.stringify(saved) !== JSON.stringify(fresh) ? { draft: saved, restored: true } : { draft: fresh, restored: false };
  });
  const [draft, setDraft] = useState<Draft>(start.draft);
  const [restored, setRestored] = useState(start.restored);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const errorRef = useRef<HTMLDivElement>(null);

  useEffect(() => { saveDraft(batch.id, draft); }, [batch.id, draft]);
  useEffect(() => { if (error || Object.keys(errors).length) errorRef.current?.focus(); }, [error, errors]);

  const setVal = (rowId: number, key: string, v: string) => setDraft((d) => ({ ...d, vals: { ...d.vals, [rowId]: { ...d.vals[rowId], [key]: v } } }));
  const editedValue = useMemo(() => Object.entries(draft.vals).some(([id, v]) => {
    const r = rows.find((x) => x.id === Number(id));
    return r && Object.entries(v).some(([k, val]) => {
      if (!["total_millimes", "amount_millimes", "invoice_date", "date", "kind"].includes(k)) return false;
      const kind = k.endsWith("millimes") ? "money" : "text";
      return outValue(kind, val) !== outValue(kind, toVal(r.normalized[k], kind));
    });
  }), [draft.vals, rows]);

  function validate(): Record<string, string> {
    const errs: Record<string, string> = {};
    const check = (r: ImportRow | undefined, specs: FieldSpec[]) => {
      if (!r || draft.excluded.includes(r.id)) return;
      for (const s of specs) {
        const v = draft.vals[r.id]?.[s.key] ?? "";
        if (s.required && !v.trim()) errs[`${r.id}.${s.key}`] = s.kind === "money" ? "Enter the amount, for example 25.500." : s.kind === "date" ? "Choose the date." : "Fill this in.";
        else if (s.kind === "money" && v.trim() && parseDt(v) === null) errs[`${r.id}.${s.key}`] = "Enter an amount in dinars, for example 25.500.";
      }
      if (r.record_type === "ledger_line" && !["sale", "expense"].includes(draft.vals[r.id]?.kind ?? "")) errs[`${r.id}.kind`] = "Choose money in or money out.";
    };
    check(invoice, INVOICE_MAIN); check(receipt, RECEIPT_MAIN); lines.forEach((l) => check(l, LEDGER_FIELDS));
    if (invoice && draft.pay && draft.pay.status !== "unpaid") {
      if (!draft.pay.date) errs["pay.date"] = "Choose the day it was paid.";
      if (draft.pay.status === "partial") {
        const paid = parseDt(draft.pay.amount);
        const total = parseDt(draft.vals[invoice.id]?.total_millimes ?? "");
        if (paid === null) errs["pay.amount"] = "Enter how much has been paid.";
        else if (total !== null && paid >= total) errs["pay.amount"] = "For a partly paid invoice, this must be less than the invoice total. Choose “Paid in full” instead.";
      }
    }
    return errs;
  }

  async function confirm() {
    const errs = validate();
    setErrors(errs);
    setError(null);
    if (Object.keys(errs).length) return;
    setBusy(true);
    try {
      for (const r of [invoice, receipt, ...lines].filter(Boolean) as ImportRow[]) {
        const excluded = draft.excluded.includes(r.id);
        if (excluded !== (r.status === "excluded")) await api(`/imports/${batch.id}/rows/${r.id}`, { method: "PATCH", json: { exclude: excluded } });
        if (excluded) continue;
        const specs = r.record_type === "document_invoice" ? [...INVOICE_MAIN, ...INVOICE_MORE] : r.record_type === "document_expense" ? [...RECEIPT_MAIN, ...RECEIPT_MORE] : [...LEDGER_FIELDS, { key: "kind", label: "", kind: "text" as const }];
        const changes: Record<string, string | number | null> = {};
        for (const s of specs) {
          const now = outValue(s.kind, draft.vals[r.id]?.[s.key] ?? "");
          const was = outValue(s.kind, toVal(r.normalized[s.key], s.kind));
          if (now !== was) changes[s.key] = now;
        }
        if (Object.keys(changes).length) await api(`/imports/${batch.id}/rows/${r.id}`, { method: "PATCH", json: { changes } });
      }
      if (invoice && draft.pay) {
        const p = draft.pay;
        const sameRow = !!payment && payment.status !== "excluded" && p.date === toVal(payment.normalized.paid_date, "date")
          && parseDt(draft.vals[invoice.id]?.total_millimes ?? "") === invoice.normalized.total_millimes;
        const unchanged = sameRow && (p.status === "paid"
          ? payment!.normalized.amount_millimes === invoice.normalized.total_millimes
          : p.status === "partial" && parseDt(p.amount) === payment!.normalized.amount_millimes);
        const stillUnpaid = p.status === "unpaid" && (!payment || payment.status === "excluded");
        if (!unchanged && !stillUnpaid) {
          await api(`/imports/${batch.id}/payment`, { method: "PUT", json: { status: p.status, paid_date: p.status === "unpaid" ? null : p.date, amount_millimes: p.status === "partial" ? parseDt(p.amount) : null } });
        }
      }
      const fresh = await api<ImportBatch>(`/imports/${batch.id}?limit=300`);
      const bad = (fresh.rows ?? []).filter((r) => r.status === "invalid" && r.record_type !== "document_payment");
      const badPay = (fresh.rows ?? []).find((r) => r.status === "invalid" && r.record_type === "document_payment");
      if (bad.length || badPay) {
        setError("Some details still need fixing. Look for the messages next to the fields.");
        onReload();
        return;
      }
      await api(`/imports/${batch.id}/confirm`, { method: "POST", json: { reviewed: true } });
      clearDraft(batch.id);
      router.push(`/merchant/records#added-${batch.id}`);
    } catch (e) {
      const msg = e instanceof ApiError && e.status === 422 ? e.message : e instanceof ApiError && e.status === 409 ? "This upload was already saved or removed. Open History to see it." : "We could not save this. Check your connection and try again.";
      setError(msg);
    } finally {
      setBusy(false);
    }
  }

  async function remove() {
    setBusy(true);
    try {
      await api(`/imports/${batch.id}/cancel`, { method: "POST" });
      clearDraft(batch.id);
      router.push("/merchant/records/add");
    } catch {
      setError("We could not remove this upload. Try again.");
      setBusy(false);
    }
  }

  const fieldFor = (r: ImportRow, s: FieldSpec) => (
    <Input key={s.key} spec={s} value={draft.vals[r.id]?.[s.key] ?? ""} onChange={(v) => setVal(r.id, s.key, v)}
      problem={problemFor(r, s.key)} error={errors[`${r.id}.${s.key}`]} />
  );
  const noRows = !invoice && !receipt && lines.length === 0;
  const statement = noRows && h.attestation;

  return (
    <div className="flex flex-col gap-5">
      <div className="flex flex-wrap items-center gap-2 text-[0.9375rem] text-ink-muted">
        <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-50 px-3 py-1 font-bold text-teal-ink"><Icon name="file" size={16} />{DOC_TYPE_LABEL[docType] ?? "Document"}</span>
        {h.is_mock_extraction && <span title="The demo reads the sample documents from stored answers, without AI.">Demo reading of a sample document</span>}
      </div>

      {restored && (
        <Notice tone="teal">
          We kept the changes you made earlier.{" "}
          <button type="button" className="inline-flex min-h-8 items-center font-bold underline" onClick={() => { const fresh = initial(); setDraft(fresh); clearDraft(batch.id); setRestored(false); }}>Start again from what we read</button>
        </Notice>
      )}
      {h.merchant_reference_mismatch && (
        <Notice tone="amber">This document seems to be addressed to another business. If it is not yours, remove it. If you save it, it will be checked before it counts.</Notice>
      )}

      <div ref={errorRef} tabIndex={-1} className="focus:outline-none">
        {(error || Object.keys(errors).length > 0) && <ErrorBox error={error ?? "Some details are missing. Look for the messages next to the fields."} />}
      </div>

      {invoice && (
        <form noValidate onSubmit={(e) => { e.preventDefault(); confirm(); }} className="flex flex-col gap-4 rounded-2xl border border-line bg-paper p-4 sm:p-6">
          {INVOICE_MAIN.map((s) => fieldFor(invoice, s))}
          <fieldset className="flex flex-col gap-2">
            <legend className="mb-1.5 text-[0.9375rem] font-bold text-ink">Has it been paid?</legend>
            {!payment && !h.payment_status && <p className="-mt-1 text-sm text-ink-muted">The document does not say. Choose what is true.</p>}
            {!payment && h.payment_status === "partial" && <p className="-mt-1 text-sm text-ink-muted">The document says it is partly paid, but we could not read how much. Enter the amount paid.</p>}
            <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
              {([["paid", "Paid in full"], ["partial", "Partly paid"], ["unpaid", "Not paid yet, or not sure"]] as [PayState, string][]).map(([v, l]) => (
                <label key={v} className={`flex min-h-12 cursor-pointer items-center gap-2 rounded-xl border px-3 text-[0.9375rem] font-semibold ${draft.pay?.status === v ? "border-navy bg-[#eef1f7] text-navy" : "border-slate-300 text-ink"}`}>
                  <input type="radio" name="paid" value={v} checked={draft.pay?.status === v} onChange={() => setDraft((d) => ({ ...d, pay: { ...d.pay!, status: v } }))} />{l}
                </label>
              ))}
            </div>
          </fieldset>
          {draft.pay?.status !== "unpaid" && (
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              {draft.pay?.status === "partial" && (
                <Input spec={{ key: "paid_amount", label: "How much has been paid?", kind: "money" }} value={draft.pay.amount}
                  onChange={(v) => setDraft((d) => ({ ...d, pay: { ...d.pay!, amount: v } }))} problem={problemFor(payment, "amount_millimes")} error={errors["pay.amount"]} />
              )}
              <Input spec={{ key: "paid_date", label: "When was it paid?", kind: "date" }} value={draft.pay?.date ?? ""}
                onChange={(v) => setDraft((d) => ({ ...d, pay: { ...d.pay!, date: v } }))} problem={problemFor(payment, "paid_date")} error={errors["pay.date"]} />
            </div>
          )}
          {draft.pay?.status === "partial" && (() => {
            const total = parseDt(draft.vals[invoice.id]?.total_millimes ?? ""); const paid = parseDt(draft.pay.amount);
            return total !== null && paid !== null && paid < total
              ? <p className="rounded-xl bg-amber-50 px-3 py-2 text-[0.9375rem] text-ink">Still to pay: <span className="amount font-bold">{money(total - paid)}</span>. It stays in your history as an open bill.</p> : null;
          })()}
          {draft.pay?.status === "unpaid" && <p className="text-sm text-ink-muted">It is saved as a bill to pay. It is not counted as money spent until it is paid.</p>}
          <More>
            {INVOICE_MORE.map((s) => fieldFor(invoice, s))}
            {(h.line_items ?? []).length > 0 && (
              <div>
                <p className="text-[0.9375rem] font-bold text-ink">Items on the invoice</p>
                <ul className="mt-1 divide-y divide-line text-[0.9375rem]">
                  {(h.line_items as { index: number; description: string; amount_millimes: number | null }[]).map((l) => (
                    <li key={l.index} className="flex justify-between gap-3 py-1.5"><span className="min-w-0">{l.description}</span><span className="amount shrink-0">{l.amount_millimes === null ? "Not readable" : tnd(l.amount_millimes)}</span></li>
                  ))}
                </ul>
              </div>
            )}
          </More>
          <Actions busy={busy} onRemove={remove} edited={editedValue} />
        </form>
      )}

      {receipt && (
        <form noValidate onSubmit={(e) => { e.preventDefault(); confirm(); }} className="flex flex-col gap-4 rounded-2xl border border-line bg-paper p-4 sm:p-6">
          {RECEIPT_MAIN.map((s) => fieldFor(receipt, s))}
          <More>{RECEIPT_MORE.map((s) => fieldFor(receipt, s))}</More>
          <Actions busy={busy} onRemove={remove} edited={editedValue} />
        </form>
      )}

      {lines.length > 0 && (
        <form noValidate onSubmit={(e) => { e.preventDefault(); confirm(); }} className="flex flex-col gap-4">
          <p className="text-[0.9375rem] text-ink">We found {lines.length} line{lines.length > 1 ? "s" : ""} on this page. Check each one. Leave out any line that is not a sale or an expense.</p>
          <ol className="flex flex-col gap-3">
            {lines.map((r, i) => {
              const out = draft.excluded.includes(r.id);
              const kindErr = errors[`${r.id}.kind`] ?? (problemFor(r, "kind")?.level === "missing" && !draft.vals[r.id]?.kind ? "We could not tell if this is money in or out. Please choose." : null);
              return (
                <li key={r.id} className={`rounded-2xl border p-4 ${out ? "border-dashed border-slate-300 bg-transparent" : "border-line bg-paper"}`}>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <p className="font-bold text-navy">Line {i + 1}{out && <span className="font-semibold text-ink-muted"> · left out</span>}</p>
                    <label className="flex min-h-11 items-center gap-2 text-[0.9375rem] font-semibold text-ink">
                      <input type="checkbox" checked={out} onChange={(e) => setDraft((d) => ({ ...d, excluded: e.target.checked ? [...d.excluded, r.id] : d.excluded.filter((x) => x !== r.id) }))} />
                      Leave out
                    </label>
                  </div>
                  {!out && (
                    <div className="mt-2 grid grid-cols-1 gap-3 sm:grid-cols-2">
                      <fieldset className="sm:col-span-2">
                        <legend className="mb-1.5 text-[0.9375rem] font-bold text-ink">Money in or out?</legend>
                        <div className="flex flex-wrap gap-2">
                          {[["sale", "Money in (sale)"], ["expense", "Money out (expense)"]].map(([v, l]) => (
                            <label key={v} className={`flex min-h-11 cursor-pointer items-center gap-2 rounded-xl border px-3 ${draft.vals[r.id]?.kind === v ? "border-navy bg-[#eef1f7]" : "border-slate-300"}`}>
                              <input type="radio" name={`kind-${r.id}`} value={v} checked={draft.vals[r.id]?.kind === v} onChange={() => setVal(r.id, "kind", v)} />{l}
                            </label>
                          ))}
                        </div>
                        {kindErr && <p className="mt-1 flex items-center gap-1 text-sm font-semibold text-red-700"><Icon name="alert" size={15} />{kindErr}</p>}
                      </fieldset>
                      {LEDGER_FIELDS.map((s) => fieldFor(r, s))}
                    </div>
                  )}
                </li>
              );
            })}
          </ol>
          <div className="rounded-2xl border border-line bg-paper p-4 sm:p-6"><Actions busy={busy} onRemove={remove} edited={editedValue} /></div>
        </form>
      )}

      {noRows && (
        <div className="flex flex-col gap-4 rounded-2xl border border-line bg-paper p-4 sm:p-6">
          {statement ? (
            <>
              <p className="text-base text-ink">This looks like a summary statement{h.attestation.issuer_name ? ` from ${h.attestation.issuer_name}` : ""}{h.attestation.stated_total_millimes ? <>, with a total of <span className="amount font-bold">{money(h.attestation.stated_total_millimes)}</span></> : null}. It is kept with your records as a statement. It does not add separate payments.</p>
              <Actions busy={busy} onRemove={remove} edited={false} />
            </>
          ) : (
            <>
              <p className="text-base text-ink">We could not find a sale, a payment or an invoice in this document.</p>
              <p className="text-[0.9375rem] text-ink-muted">Try a clearer photo, or type the amount yourself on the Add a document page.</p>
              <div className="flex flex-wrap gap-2">
                <Button variant="primary" onClick={remove} disabled={busy}>Remove and try another document</Button>
              </div>
            </>
          )}
        </div>
      )}
    </div>
  );
}

function Actions({ busy, onRemove, edited }: { busy: boolean; onRemove: () => void; edited: boolean }) {
  return (
    <div className="flex flex-col gap-3 border-t border-line pt-4">
      {edited && <p className="flex items-start gap-2 text-sm text-ink-muted"><Icon name="info" size={16} className="mt-0.5" />You changed an amount or a date. That is fine: we note that you corrected it, and partners see it as information you provided.</p>}
      <p className="text-[0.9375rem] text-ink">By confirming, you say these details match your document.</p>
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
        <Button type="submit" variant="cta" size="lg" disabled={busy}>{busy ? "Saving…" : <><Icon name="check" size={20} strokeWidth={2.2} />Confirm and save</>}</Button>
        <Button variant="quiet" onClick={onRemove} disabled={busy}>Remove this upload</Button>
      </div>
    </div>
  );
}

/** Exports and partner records: many lines, so a summary first and every line on request. */
export function ExportReview({ batch, onReload }: { batch: ImportBatch; onReload: () => void }) {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const rows = batch.rows ?? [];
  const s = batch.summary ?? {};
  const h = batch.header ?? {};
  const invalid = rows.filter((r) => r.status === "invalid");
  const valid = rows.filter((r) => r.status === "valid");
  const dates = valid.map((r) => String(r.normalized.order_date ?? r.normalized.invoice_date ?? r.normalized.settlement_date ?? "")).filter(Boolean).sort();
  const partner = batch.source_kind.startsWith("partner_");

  async function confirm() {
    setBusy(true); setError(null);
    try {
      await api(`/imports/${batch.id}/confirm`, { method: "POST", json: { reviewed: true } });
      router.push(`/merchant/records#added-${batch.id}`);
    } catch (e) {
      setError(e instanceof ApiError && e.status === 409 ? "This was already saved or removed. Open History to see it." : "We could not save this. Try again.");
      setBusy(false);
    }
  }
  async function toggle(r: ImportRow) {
    try {
      await api(`/imports/${batch.id}/rows/${r.id}`, { method: "PATCH", json: { exclude: r.status !== "excluded" } });
      onReload();
    } catch { setError("We could not change this line. Try again."); }
  }
  async function remove() {
    setBusy(true);
    try { await api(`/imports/${batch.id}/cancel`, { method: "POST" }); router.push("/merchant/records"); } catch { setError("We could not remove this. Try again."); setBusy(false); }
  }
  const line = (r: ImportRow) => {
    const n = r.normalized as Record<string, string | number | null>;
    const m = (k: string) => (typeof n[k] === "number" ? money(n[k] as number) : "");
    switch (r.record_type) {
      case "delivery_parcel": return `Parcel ${n.parcel_id ?? ""} · ${String(n.status ?? "").replace("_", " ")} · ${m("cod_millimes")}`;
      case "delivery_settlement": return `Courier payout ${n.settlement_ref ?? ""} · ${formatDate(String(n.settlement_date ?? ""))} · ${m("settlement_millimes")}`;
      case "supplier_invoice": case "supplier_row": return `Invoice ${n.invoice_id ?? ""} · ${formatDate(String(n.invoice_date ?? ""))} · ${m("total_millimes")}`;
      default: return `Line ${r.row_index + 1}`;
    }
  };

  return (
    <div className="flex flex-col gap-5">
      {partner && <Notice tone="amber">{h.label ?? "Simulated partner data"}. Records come straight from the partner and cannot be edited; you can leave lines out.</Notice>}
      <section className="rounded-2xl border border-line bg-paper p-4 sm:p-6">
        <p className="inline-flex items-center gap-1.5 rounded-full bg-emerald-50 px-3 py-1 text-[0.9375rem] font-bold text-teal-ink"><Icon name="truck" size={16} />{SOURCE_KIND_LABEL[batch.source_kind] ?? "Records"}</p>
        <dl className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-3">
          <div><dt className="text-sm text-ink-muted">Ready to save</dt><dd className="amount text-2xl font-extrabold text-navy">{s.valid_rows ?? valid.length}</dd></div>
          <div><dt className="text-sm text-ink-muted">With a problem (left out)</dt><dd className="amount text-2xl font-extrabold text-navy">{s.invalid_rows ?? invalid.length}</dd></div>
          <div><dt className="text-sm text-ink-muted">Dates</dt><dd className="text-base font-bold text-ink">{dates.length ? `${formatDate(dates[0])} to ${formatDate(dates[dates.length - 1])}` : "Not stated"}</dd></div>
        </dl>
        {invalid.length > 0 && (
          <div className="mt-4">
            <p className="font-bold text-ink">Lines with a problem</p>
            <ul className="mt-1 flex flex-col gap-1 text-[0.9375rem]">
              {invalid.slice(0, 8).map((r) => (
                <li key={r.id} className="flex items-start gap-2"><Icon name="alert" size={16} className="mt-0.5 text-amber-700" /><span>Line {r.row_index + 1}: {r.errors.map((e) => e.message).join("; ")}</span></li>
              ))}
            </ul>
            {invalid.length > 8 && <p className="text-sm text-ink-muted">and {invalid.length - 8} more.</p>}
            <p className="mt-1 text-sm text-ink-muted">These lines are not saved. Records already in your history are never counted twice.</p>
          </div>
        )}
        <div className="mt-4">
          <More label={`See every line (${batch.rows_total ?? rows.length})`}>
            <ul className="max-h-96 divide-y divide-line overflow-y-auto text-[0.9375rem]">
              {rows.map((r) => (
                <li key={r.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
                  <span className={`min-w-0 ${r.status === "excluded" ? "text-ink-muted line-through" : "text-ink"}`}>{line(r)}{r.status === "invalid" && <span className="ml-1 font-semibold text-amber-800">(problem)</span>}</span>
                  {r.status !== "invalid" && <button type="button" onClick={() => toggle(r)} className="min-h-9 px-1 text-sm font-bold text-teal-ink underline">{r.status === "excluded" ? "Include" : "Leave out"}</button>}
                </li>
              ))}
            </ul>
          </More>
        </div>
        {!partner && (
          <div className="mt-3">
            <More label="Technical view: edit line values">
              <ImportReview batchId={batch.id} embedded onDone={onReload} />
            </More>
          </div>
        )}
        <ErrorBox error={error} />
        <div className="mt-4 flex flex-col gap-2 border-t border-line pt-4 sm:flex-row sm:items-center">
          <Button variant="cta" size="lg" onClick={confirm} disabled={busy}>{busy ? "Saving…" : <><Icon name="check" size={20} strokeWidth={2.2} />Confirm and save</>}</Button>
          <Button variant="quiet" onClick={remove} disabled={busy}>Remove this upload</Button>
        </div>
      </section>
    </div>
  );
}
