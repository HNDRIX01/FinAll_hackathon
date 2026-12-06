"use client";

// Import wizard step 2-4: preview -> review/correct -> confirm. Nothing is posted to the
// canonical history before confirmation; corrections are audited and downgrade confidence.

import { useEffect, useState } from "react";
import { api, type ImportBatch, type ImportRow } from "@/lib/api";
import { tnd } from "@/lib/format";
import { Badge, Button, Card, ErrorBox, Notice, inputCls } from "./ui";

const EDITABLE: Record<string, string[]> = {
  delivery_parcel: ["status", "delivered_date", "cod_millimes", "fee_millimes", "refund_millimes"],
  supplier_row: ["invoice_date", "due_date", "total_millimes"],
  document_invoice: ["reference", "invoice_date", "due_date", "total_millimes"],
  document_payment: ["payment_ref", "paid_date", "amount_millimes"],
  document_expense: ["reference", "date", "amount_millimes"],
  ledger_line: ["date", "kind", "amount_millimes"],
};

function summaryOf(r: ImportRow): string {
  const n = r.normalized as Record<string, string | number | null>;
  const money = (k: string) => (typeof n[k] === "number" ? tnd(n[k] as number) : "—");
  switch (r.record_type) {
    case "delivery_parcel": return `${n.parcel_id} · ${n.status} · COD ${money("cod_millimes")} · fee ${money("fee_millimes")}`;
    case "delivery_settlement": return `Payout ${n.settlement_ref} · ${n.settlement_date} · ${money("settlement_millimes")}`;
    case "supplier_invoice": return `Invoice ${n.invoice_id} · ${n.invoice_date} → due ${n.due_date} · ${money("total_millimes")} · ${(n.payments as unknown as unknown[] | undefined)?.length ?? 0} payment(s)`;
    case "supplier_row": return `Invoice ${n.invoice_id} · ${n.invoice_date} → due ${n.due_date} · ${money("total_millimes")}`;
    case "document_invoice": return `Invoice ${n.reference} · ${n.invoice_date} → due ${n.due_date ?? "—"} · total ${money("total_millimes")}`;
    case "document_payment": return `Payment ${n.payment_ref} · ${n.paid_date} · ${money("amount_millimes")}`;
    case "document_expense": return `Receipt ${n.reference} · ${n.date} · ${money("amount_millimes")}`;
    case "ledger_line": return `${n.date} · ${n.kind} · ${money("amount_millimes")} · ${n.description ?? ""}`;
    default: return JSON.stringify(n).slice(0, 120);
  }
}

function RowEditor({ batch, row, onSaved }: { batch: ImportBatch; row: ImportRow; onSaved: () => void }) {
  const fields = EDITABLE[row.record_type] ?? [];
  const [vals, setVals] = useState<Record<string, string>>(
    Object.fromEntries(fields.map((f) => [f, row.normalized[f] === null || row.normalized[f] === undefined ? "" : String(row.normalized[f])])));
  const [error, setError] = useState<string | null>(null);
  async function save() {
    const changes: Record<string, string | number> = {};
    for (const f of fields) {
      const orig = row.normalized[f] === null || row.normalized[f] === undefined ? "" : String(row.normalized[f]);
      if (vals[f] !== orig) changes[f] = f.endsWith("_millimes") ? Number(vals[f]) : vals[f];
    }
    try {
      await api(`/imports/${batch.id}/rows/${row.id}`, { method: "PATCH", json: { changes } });
      onSaved();
    } catch (e) {
      setError((e as Error).message);
    }
  }
  return (
    <div className="mt-2 flex flex-wrap items-end gap-2 rounded bg-slate-50 p-2">
      {fields.map((f) => (
        <label key={f} className="flex flex-col text-xs">
          {f}
          <input className={inputCls} value={vals[f]} onChange={(e) => setVals({ ...vals, [f]: e.target.value })} />
        </label>
      ))}
      <Button variant="secondary" onClick={save}>Save correction</Button>
      <span className="text-xs text-amber-800">Amount/date corrections are audited and downgrade the record to self-reported (30%).</span>
      <ErrorBox error={error} />
    </div>
  );
}

/** Technical line-by-line view. `embedded` hides its own confirm/cancel: the everyday review page (D36) owns
 *  those actions and shows this only behind "Technical view" for line edits. */
export function ImportReview({ batchId, onDone, embedded = false }: { batchId: number; onDone?: () => void; embedded?: boolean }) {
  const [batch, setBatch] = useState<ImportBatch | null>(null);
  const [onlyProblems, setOnlyProblems] = useState(false);
  const [reviewed, setReviewed] = useState(false);
  const [editing, setEditing] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [tick, setTick] = useState(0);

  useEffect(() => {
    let cancelled = false;
    api<ImportBatch>(`/imports/${batchId}?limit=300&only_problems=${onlyProblems}`)
      .then((b) => !cancelled && setBatch(b))
      .catch((e: Error) => !cancelled && setError(e.message));
    return () => { cancelled = true; };
  }, [batchId, onlyProblems, tick]);

  if (!batch) return <Card title={`Import #${batchId}`}><ErrorBox error={error} /><p className="text-sm text-slate-500">Loading preview…</p></Card>;
  const h = batch.header ?? {};
  const isDoc = batch.source_kind === "document";
  const isPartner = batch.source_kind.startsWith("partner_");
  const editable = batch.status === "parsed";

  async function act(path: string, json?: unknown) {
    setBusy(true);
    setError(null);
    try {
      await api(path, { method: "POST", json });
      setTick((t) => t + 1);
      onDone?.();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function toggleExclude(row: ImportRow) {
    try {
      await api(`/imports/${batch!.id}/rows/${row.id}`, { method: "PATCH", json: { exclude: row.status !== "excluded" } });
      setTick((t) => t + 1);
    } catch (e) {
      setError((e as Error).message);
    }
  }

  return (
    <Card title={<>Import #{batch.id} · {batch.source_kind} <Badge tone={batch.status === "confirmed" ? "green" : batch.status === "parsed" ? "blue" : "amber"}>{batch.status}</Badge></>}>
      <div className="flex flex-col gap-2 text-sm">
        {isPartner && <Notice tone="amber">{h.label ?? "SIMULATED partner data"} · period completeness: {h.period_completeness?.completeness ?? "unknown"}</Notice>}
        {batch.status === "duplicate" && <Notice tone="amber">{batch.summary?.message} (original import #{batch.duplicate_of_batch_id})</Notice>}
        {isDoc && (
          <div className="rounded border border-slate-200 p-2">
            <div className="flex flex-wrap gap-2">
              <Badge tone={h.is_mock_extraction ? "amber" : "blue"}>{h.is_mock_extraction ? "MOCK extraction (no LLM call)" : `Live extraction · ${batch.extraction_provider}`}</Badge>
              <Badge>type: {h.document_type}</Badge>
              <Badge tone={h.stamp_visible ? "blue" : "gray"}>stamp visible: {String(h.stamp_visible)}</Badge>
              {h.issuer && <Badge tone={h.issuer.registry_match ? "green" : "gray"}>issuer registry: {h.issuer.registry_match ? "match" : "no match"}</Badge>}
              {Object.entries(h.checks ?? {}).map(([k, v]) => <Badge key={k} tone={v === "match" || v === "passed" || v === "valid" || v === "present" || v === "consistent" || v === "TND" ? "green" : "amber"}>{k}: {String(v)}</Badge>)}
            </div>
            <p className="mt-1 text-xs text-slate-600">AI output is untrusted: it only proposes fields. A visible stamp is not authentication; the 90% tier requires issuer registry match, structure checks, your review and no open flags.</p>
            {(h.warnings ?? []).length > 0 && <ul className="mt-1 list-disc pl-5 text-xs text-amber-900">{(h.warnings as string[]).map((w) => <li key={w}>{w}</li>)}</ul>}
            {(h.line_items ?? []).length > 0 && (
              <details className="mt-1 text-xs"><summary className="cursor-pointer">Extracted line items ({h.line_items.length}) — used for the sum check, not posted separately</summary>
                <ul className="pl-4">{(h.line_items as { index: number; kind: string; description: string; amount_millimes: number | null }[]).map((l) => <li key={l.index}>{l.kind} · {l.description} · {tnd(l.amount_millimes)}</li>)}</ul>
              </details>
            )}
          </div>
        )}
        <div className="flex flex-wrap items-center gap-3 text-xs text-slate-600">
          <span>Rows: {batch.summary?.rows ?? 0} · valid {batch.summary?.valid_rows ?? 0} · invalid {batch.summary?.invalid_rows ?? 0} · excluded {batch.summary?.excluded_rows ?? 0}</span>
          <label className="flex items-center gap-1"><input type="checkbox" checked={onlyProblems} onChange={(e) => setOnlyProblems(e.target.checked)} /> only rows with problems</label>
        </div>
        {(batch.summary?.errors ?? []).length > 0 && <ErrorBox error={(batch.summary.errors as string[]).join("; ")} />}
        <div className="max-h-80 overflow-y-auto rounded border border-slate-100">
          <table className="w-full text-xs">
            <tbody>
              {(batch.rows ?? []).map((r) => (
                <tr key={r.id} className="border-t border-slate-100 align-top">
                  <td className="p-1"><Badge tone={r.status === "valid" ? "green" : r.status === "excluded" ? "gray" : "red"}>{r.status}</Badge></td>
                  <td className="p-1 text-slate-500">{r.record_type}</td>
                  <td className="p-1">
                    {summaryOf(r)}
                    {r.corrected_fields.length > 0 && <Badge tone="amber">corrected: {r.corrected_fields.join(", ")}</Badge>}
                    {r.errors.map((e, i) => <div key={i} className="text-red-700">✕ {e.field}: {e.message}</div>)}
                    {r.warnings.map((w, i) => <div key={i} className="text-amber-800">⚠ {w.field}: {w.message}</div>)}
                    {editing === r.id && <RowEditor batch={batch} row={r} onSaved={() => { setEditing(null); setTick((t) => t + 1); }} />}
                  </td>
                  <td className="whitespace-nowrap p-1">
                    {editable && !isPartner && EDITABLE[r.record_type] && <button className="mr-2 text-blue-700 underline" onClick={() => setEditing(editing === r.id ? null : r.id)}>edit</button>}
                    {editable && <button className="text-slate-600 underline" onClick={() => toggleExclude(r)}>{r.status === "excluded" ? "include" : "exclude"}</button>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {(batch.rows_total ?? 0) > (batch.rows?.length ?? 0) && <p className="p-1 text-xs text-slate-500">Showing {batch.rows?.length} of {batch.rows_total} rows.</p>}
        </div>
        {editable && !embedded && (
          <div className="flex flex-wrap items-center gap-3">
            <label className="flex items-center gap-1 text-sm"><input type="checkbox" checked={reviewed} onChange={(e) => setReviewed(e.target.checked)} />I reviewed these values{isDoc ? " against the original document (required)" : ""}</label>
            <Button disabled={busy || (isDoc && !reviewed)} onClick={() => act(`/imports/${batch.id}/confirm`, { reviewed })}>Confirm import</Button>
            <Button variant="secondary" disabled={busy} onClick={() => act(`/imports/${batch.id}/cancel`)}>Cancel</Button>
          </div>
        )}
        {batch.status === "confirmed" && batch.summary?.posting && (
          <Notice tone="green">
            Posted: {batch.summary.posting.created} new · {batch.summary.posting.corroborated} corroborated (no double count) ·{" "}
            {batch.summary.posting.already_present} already present · {batch.summary.posting.conflicts} conflict(s) sent to review
            {batch.summary.settlements_checked !== undefined && ` · ${batch.summary.settlements_checked} COD payouts reconciled, ${batch.summary.settlement_mismatches} mismatched`}
            {(batch.summary.flags_raised ?? []).length > 0 && ` · review flags: ${batch.summary.flags_raised.length}`}
          </Notice>
        )}
        <ErrorBox error={error} />
      </div>
    </Card>
  );
}
