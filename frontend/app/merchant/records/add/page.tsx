"use client";

// Add a document (D36). The whole page is the upload: choose a file or take a photo, and reading starts at
// once. The user never picks a source kind or extraction setting; the backend detects the type (D37).
// Success opens the review page. Cancel and retry are always available; nothing is saved before review.

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState, type DragEvent } from "react";
import { Icon } from "@/components/Icon";
import { Shell } from "@/components/Shell";
import { Button, ButtonLink, ErrorBox, Field, inputCls } from "@/components/ui";
import { api, ApiError, type ImportBatch } from "@/lib/api";
import { formatDate, parseDt } from "@/lib/format";

const ACCEPT = ".pdf,.png,.jpg,.jpeg,.csv,.xlsx,application/pdf,image/png,image/jpeg";
const MAX_BYTES = 10 * 1024 * 1024;
const STAGES = ["Reading your document…", "Finding the important information…", "Preparing your information for review…"];

function checkFile(f: File): string | null {
  if (!/\.(pdf|png|jpe?g|csv|xlsx)$/i.test(f.name)) return "We can read PDF files, photos (JPG or PNG) and export files (CSV or Excel). Choose one of those.";
  if (f.size > MAX_BYTES) return "This file is too big. Choose a file under 10 MB, or take a smaller photo.";
  if (f.size === 0) return "This file is empty. Choose another file.";
  return null;
}

/** Plain words for upload failures; technical details never reach the screen. */
function friendly(e: unknown): string {
  if (e instanceof ApiError) {
    if (e.status === 413) return "This file is too big. Choose a file under 10 MB.";
    if (e.code === "unrecognised_spreadsheet") return e.message;
    if (e.status === 422 && /Unsupported file type|ZIP container|not valid UTF-8|binary data/i.test(e.message)) return "We cannot open this kind of file. Use a PDF, a photo (JPG or PNG), or an export file (CSV or Excel).";
    if (e.status === 422 && /too many pages/i.test(e.message)) return "This PDF has too many pages. Upload the pages that matter, a few at a time.";
    if (e.status === 422 && /Empty file/i.test(e.message)) return "This file is empty. Choose another file.";
    if (e.status === 401 || e.status === 403) return "Your session has ended. Sign in again, then add the document.";
    if (e.status >= 500) return "Reading documents is not available right now. Try again in a moment.";
  }
  if (e instanceof TypeError) return "We could not reach Inclusion. Check your connection and try again.";
  return "We could not read this document. Try again, or choose a clearer photo or another file.";
}

type Phase = { kind: "pick" } | { kind: "reading"; file: File } | { kind: "error"; file: File | null; message: string }
  | { kind: "duplicate"; batch: ImportBatch } | { kind: "cancelled" };

function Uploader() {
  const router = useRouter();
  const [phase, setPhase] = useState<Phase>({ kind: "pick" });
  const [stage, setStage] = useState(0);
  const [dragging, setDragging] = useState(false);
  const abort = useRef<AbortController | null>(null);
  const fileInput = useRef<HTMLInputElement>(null);
  const cameraInput = useRef<HTMLInputElement>(null);
  const statusRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (phase.kind !== "reading") return;
    const t1 = window.setTimeout(() => setStage(1), 1600);
    const t2 = window.setTimeout(() => setStage(2), 3600);
    return () => { window.clearTimeout(t1); window.clearTimeout(t2); };
  }, [phase]);
  useEffect(() => { if (phase.kind !== "pick" && phase.kind !== "reading") statusRef.current?.focus(); }, [phase]);
  useEffect(() => () => abort.current?.abort(), []);

  async function start(file: File) {
    const problem = checkFile(file);
    if (problem) { setPhase({ kind: "error", file: null, message: problem }); return; }
    const ctrl = new AbortController();
    abort.current = ctrl;
    setStage(0);
    setPhase({ kind: "reading", file });
    try {
      const form = new FormData();
      form.append("file", file);
      form.append("source_kind", "auto");
      const b = await api<ImportBatch>("/imports/files", { method: "POST", body: form, signal: ctrl.signal });
      if (ctrl.signal.aborted) return;
      if (b.status === "duplicate") { setPhase({ kind: "duplicate", batch: b }); return; }
      if (b.status === "failed") {
        setPhase({ kind: "error", file, message: "We could not read this export file. It is missing some columns we need. Ask your partner for the full export, or upload a photo of the document instead." });
        return;
      }
      router.push(`/merchant/records/review#${b.id}`);
    } catch (e) {
      if (ctrl.signal.aborted || (e as Error).name === "AbortError") return;
      setPhase({ kind: "error", file, message: friendly(e) });
    }
  }
  function cancel() {
    abort.current?.abort();
    setPhase({ kind: "cancelled" });
  }
  function choose(files: FileList | null) {
    const f = files?.[0];
    if (f) start(f);
  }
  function onDrop(e: DragEvent) {
    e.preventDefault();
    setDragging(false);
    if (phase.kind !== "reading") choose(e.dataTransfer.files);
  }

  if (phase.kind === "reading") {
    return (
      <section aria-labelledby="reading-title" className="rounded-[1.375rem] border border-line bg-paper p-6 sm:p-8">
        <div className="flex items-center gap-3">
          <span className="grid h-12 w-12 shrink-0 place-items-center rounded-full bg-emerald-50 text-teal-ink"><Icon name="file" size={24} /></span>
          <div className="min-w-0">
            <h2 id="reading-title" className="text-xl font-bold text-navy">Reading your document</h2>
            <p className="truncate text-[0.9375rem] text-ink-muted">{phase.file.name}</p>
          </div>
        </div>
        <ol className="mt-6 flex flex-col gap-3" aria-label="Progress">
          {STAGES.map((s, i) => (
            <li key={s} className={`flex items-center gap-3 text-base ${i <= stage ? "font-semibold text-ink" : "text-ink-muted"}`}>
              <span className={`grid h-7 w-7 shrink-0 place-items-center rounded-full ${i < stage ? "bg-success-soft text-success" : i === stage ? "bg-navy text-ivory" : "bg-slate-100 text-ink-muted"}`}>
                {i < stage ? <Icon name="check" size={16} strokeWidth={2.4} /> : i === stage ? <span className="h-2 w-2 animate-pulse rounded-full bg-ivory" /> : <span className="h-2 w-2 rounded-full bg-slate-300" />}
              </span>
              {s}
              <span className="sr-only">{i < stage ? " (done)" : i === stage ? " (now)" : ""}</span>
            </li>
          ))}
        </ol>
        <p className="sr-only" aria-live="polite">{STAGES[stage]}</p>
        <p className="mt-5 text-[0.9375rem] text-ink-muted">This can take up to a minute for a long document. Nothing is saved until you check and confirm.</p>
        <div className="mt-5"><Button variant="secondary" onClick={cancel}>Cancel</Button></div>
      </section>
    );
  }

  return (
    <div className="flex flex-col gap-5">
      {phase.kind === "error" && (
        <div ref={statusRef} tabIndex={-1} className="focus:outline-none">
          <ErrorBox error={phase.message} />
          {phase.file && (
            <div className="mt-2 flex flex-wrap gap-2">
              <Button variant="primary" onClick={() => start(phase.file!)}><Icon name="repeat" size={17} />Try again</Button>
            </div>
          )}
        </div>
      )}
      {phase.kind === "cancelled" && (
        <p ref={statusRef} tabIndex={-1} role="status" className="flex items-center gap-2 rounded-xl border border-line bg-paper p-3 text-[0.9375rem] text-ink focus:outline-none">
          <Icon name="info" size={18} className="text-teal-ink" />Cancelled. Nothing was saved. You can choose the document again.
        </p>
      )}
      {phase.kind === "duplicate" && (
        <div ref={statusRef} tabIndex={-1} role="status" className="rounded-2xl border border-line bg-paper p-4 focus:outline-none sm:p-5">
          <p className="flex items-center gap-2 text-lg font-bold text-navy"><Icon name="check" size={20} strokeWidth={2.2} />You already added this document</p>
          <p className="mt-1 text-[0.9375rem] text-ink">It was saved on {formatDate(phase.batch.created_at)} or earlier, so it is already in your history. A document never counts twice.</p>
          <div className="mt-3 flex flex-wrap gap-2">
            <ButtonLink href="/merchant/records" variant="primary" size="sm">Open History</ButtonLink>
          </div>
        </div>
      )}

      <div onDragOver={(e) => { e.preventDefault(); setDragging(true); }} onDragLeave={() => setDragging(false)} onDrop={onDrop}
        className={`flex flex-col items-center gap-4 rounded-[1.375rem] border-2 border-dashed px-5 py-10 text-center transition-colors duration-150 sm:py-14 ${dragging ? "border-navy bg-[#eef1f7]" : "border-slate-300 bg-paper"}`}>
        <span className="grid h-16 w-16 place-items-center rounded-full bg-emerald-50 text-teal-ink"><Icon name="upload" size={32} /></span>
        <div className="max-w-md">
          <h2 className="text-xl font-bold text-navy">Choose a photo or a file</h2>
          <p className="mt-1 text-base text-ink-muted">A receipt, a supplier invoice, a page of your sales notebook, or an export from a delivery or supplier partner.</p>
        </div>
        <div className="flex w-full flex-col items-stretch justify-center gap-2 sm:w-auto sm:flex-row">
          <Button variant="cta" size="lg" onClick={() => fileInput.current?.click()}><Icon name="upload" size={20} strokeWidth={2} />Choose a file</Button>
          <Button variant="secondary" size="lg" className="[@media(pointer:fine)]:hidden" onClick={() => cameraInput.current?.click()}><Icon name="camera" size={20} />Take a photo</Button>
        </div>
        <input ref={fileInput} type="file" aria-label="Choose a file" accept={ACCEPT} className="hidden" tabIndex={-1} onChange={(e) => { choose(e.target.files); e.target.value = ""; }} />
        <input ref={cameraInput} type="file" aria-label="Take a photo" accept="image/*" capture="environment" className="hidden" tabIndex={-1} onChange={(e) => { choose(e.target.files); e.target.value = ""; }} />
        <p className="text-sm text-ink-muted">PDF, JPG, PNG, CSV or Excel, up to 10 MB. <span className="hidden [@media(pointer:fine)]:inline">You can also drop a file here.</span></p>
      </div>

      <ul className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        {[
          { icon: "eye" as const, text: "We read the important details for you." },
          { icon: "pencil" as const, text: "You check them and fix anything wrong." },
          { icon: "lock" as const, text: "Nothing is saved until you confirm." },
        ].map((x) => (
          <li key={x.text} className="flex items-start gap-2 text-[0.9375rem] text-ink">
            <Icon name={x.icon} size={19} className="mt-0.5 text-teal-ink" />{x.text}
          </li>
        ))}
      </ul>
      <p className="text-sm text-ink-muted">This demo works with synthetic sample documents (in <span translate="no">backend/fixtures/uploads</span>). Do not upload real personal documents.</p>
    </div>
  );
}

function ManualEntry() {
  const [form, setForm] = useState({ date: "", kind: "sale", amount: "", what: "" });
  const [errors, setErrors] = useState<{ date?: string; amount?: string }>({});
  const [busy, setBusy] = useState(false);
  const [saved, setSaved] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [key, setKey] = useState<string | null>(null);
  async function save() {
    const amount = parseDt(form.amount);
    const errs: typeof errors = {};
    if (!form.date) errs.date = "Choose the day it happened.";
    if (amount === null) errs.amount = "Enter the amount, for example 25.";
    setErrors(errs);
    if (Object.keys(errs).length) return;
    setBusy(true); setError(null); setSaved(null);
    const k = key ?? crypto.randomUUID();
    setKey(k);
    try {
      await api("/ledger/entries", { method: "POST", json: { entry_date: form.date, kind: form.kind, amount_millimes: amount, description: form.what.trim(), idempotency_key: `ui-${k}` } });
      setSaved(form.kind === "sale" ? "Cash sale saved." : "Expense saved.");
      setForm({ ...form, amount: "", what: "" });
      setKey(null);
    } catch (e) {
      setError(e instanceof ApiError && /future/i.test(e.message) ? "The date cannot be in the future." : "We could not save this. Try again.");
    } finally {
      setBusy(false);
    }
  }
  return (
    <details className="group rounded-2xl border border-line bg-paper">
      <summary className="flex min-h-14 items-center gap-3 px-4 py-3 sm:px-5">
        <Icon name="pencil" size={20} className="text-teal-ink" />
        <span className="min-w-0 flex-1"><span className="block font-bold text-ink">No document? Type a cash sale or expense</span>
          <span className="block text-sm text-ink-muted">Saved as information you provided.</span></span>
        <Icon name="chevronDown" size={18} className="text-ink-muted transition-transform duration-150 group-open:rotate-180" />
      </summary>
      <form noValidate onSubmit={(e) => { e.preventDefault(); save(); }} className="grid grid-cols-1 gap-3 border-t border-line p-4 sm:grid-cols-2 sm:p-5">
        <fieldset className="sm:col-span-2">
          <legend className="mb-1.5 text-[0.9375rem] font-bold text-ink">What was it?</legend>
          <div className="flex flex-wrap gap-2">
            {[{ v: "sale", l: "Money in (a sale)" }, { v: "expense", l: "Money out (an expense)" }].map((o) => (
              <label key={o.v} className={`flex min-h-11 cursor-pointer items-center gap-2 rounded-xl border px-3 ${form.kind === o.v ? "border-navy bg-[#eef1f7]" : "border-slate-300"}`}>
                <input type="radio" name="kind" value={o.v} checked={form.kind === o.v} onChange={() => setForm({ ...form, kind: o.v })} />{o.l}
              </label>
            ))}
          </div>
        </fieldset>
        <Field label="Day" error={errors.date}><input type="date" name="date" className={inputCls} aria-invalid={!!errors.date} value={form.date} onChange={(e) => setForm({ ...form, date: e.target.value })} /></Field>
        <Field label="Amount in dinars (DT)" error={errors.amount}><input name="amount" inputMode="decimal" autoComplete="off" className={inputCls} aria-invalid={!!errors.amount} placeholder="For example, 25" value={form.amount} onChange={(e) => setForm({ ...form, amount: e.target.value })} /></Field>
        <div className="sm:col-span-2"><Field label="What it was (optional)"><input name="what" maxLength={120} className={`${inputCls} w-full`} placeholder="For example, market sales" value={form.what} onChange={(e) => setForm({ ...form, what: e.target.value })} /></Field></div>
        <div className="flex flex-wrap items-center gap-3 sm:col-span-2">
          <Button type="submit" variant="primary" disabled={busy}>{busy ? "Saving…" : "Save"}</Button>
          {saved && <span role="status" className="flex items-center gap-1.5 font-semibold text-success"><Icon name="check" size={17} />{saved} <Link href="/merchant/records" className="underline">See it in History</Link></span>}
        </div>
        <div className="sm:col-span-2"><ErrorBox error={error} /></div>
      </form>
    </details>
  );
}

export default function AddDocumentPage() {
  return (
    <Shell role="merchant" active="/merchant/records" back={{ href: "/merchant/records/new", label: "Add activity" }}
      title="Add a document" intro="Upload a receipt, an invoice or a notebook page. We read it, you check it.">
      {() => (
        <div className="flex max-w-3xl flex-col gap-5">
          <Uploader />
          <ManualEntry />
          <p className="text-[0.9375rem] text-ink-muted">Work with a delivery or supplier partner? <Link href="/merchant/sources" className="font-bold text-teal-ink">Connect a partner</Link> to bring in their records directly.</p>
        </div>
      )}
    </Shell>
  );
}
