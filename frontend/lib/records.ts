"use client";

// Money history, record detail and the document upload/review flow (D36–D40).
// Every label and status comes from the backend; the UI never derives verification or confidence.

import { useSyncExternalStore } from "react";
import type { IconName } from "@/components/Icon";

export type HistoryStatus = { code: string; label: string; tone: "good" | "attention" | "neutral" };
export type HistoryItem = {
  id: string;
  event_id: number | null;
  date: string;
  type: "money_in" | "money_out" | "savings" | "invoice" | "receivable" | "waiting" | "other";
  title: string;
  counterparty: string | null;
  note: string | null;
  amount_millimes: number;
  direction: "in" | "out" | "none";
  status: HistoryStatus | null;
  outstanding_millimes: number | null;
  parcels: number | null;
  source: string | null;
  simulated: boolean;
  batch_ids: number[];
};
export type HistoryPage = { items: HistoryItem[]; total: number; offset: number; limit: number; view: string };
export type HistoryView = "all" | "in" | "out" | "documents" | "savings";

export type HistoryDetail = {
  item: HistoryItem;
  facts: { label: string; value: string; kind: "text" | "date" | "money" }[];
  payment: { total_millimes: number; paid_millimes: number; outstanding_millimes: number; due_date: string | null;
    payments: { event_id: number; date: string; amount_millimes: number }[] } | null;
  payout: { parcels: number; delivered: number; returned: number; sales_millimes: number; fees_millimes: number;
    refunds_millimes: number; net_millimes: number } | null;
  related: { event_id: number; title: string; amount_millimes: number; date: string }[];
  verification: { code: string; label: string; explanation: string };
  sources: { kind: string; label: string; role: string; simulated: boolean;
    document: { id: number; filename: string; mime_type: string; uploaded_at: string } | null }[];
  checks: { id: number; title: string; explanation: string; is_correction_request: boolean }[];
  correction_requested: boolean;
  can_request_correction: boolean;
};

/** Icon for a history line: what kind of money movement or record it is. */
export function itemIcon(it: HistoryItem): IconName {
  if (it.type === "savings") return "save";
  if (it.type === "invoice") return "file";
  if (it.type === "receivable") return "clock";
  if (it.source === "voice") return "mic";
  if (it.type === "waiting") return "truck";
  if (it.title === "Courier payout") return "truck";
  if (it.title === "Reward") return "gift";
  if (it.source === "notebook") return "notebook";
  if (it.source === "document") return "receipt";
  if (it.direction === "in") return "receive";
  if (it.direction === "out") return "send";
  return "file";
}

function subscribeHash(cb: () => void) {
  window.addEventListener("hashchange", cb);
  return () => window.removeEventListener("hashchange", cb);
}

/** The URL hash without "#"; null until the page is running in the browser (static routes cannot use
 *  search params, so ids travel in the hash). */
export function useHash(): string | null {
  return useSyncExternalStore(subscribeHash, () => window.location.hash.replace(/^#/, ""), () => null);
}

/** A numeric id from the hash ("#12", or "#added-12" with a prefix): undefined before the browser has read
 *  it, null when there is none. */
export function useHashNumber(prefix = ""): number | null | undefined {
  const h = useHash();
  if (h === null) return undefined;
  const raw = prefix ? (h.startsWith(prefix) ? h.slice(prefix.length) : "") : h;
  const n = Number(raw);
  return raw && Number.isInteger(n) && n > 0 ? n : null;
}

/** Unsaved review corrections survive going back and forth (sessionStorage, per import). */
export const draftKey = (batchId: number) => `inclusion.review-draft.${batchId}`;
export function loadDraft<T>(batchId: number): T | null {
  try {
    const raw = window.sessionStorage.getItem(draftKey(batchId));
    return raw ? (JSON.parse(raw) as T) : null;
  } catch {
    return null;
  }
}
export function saveDraft(batchId: number, value: unknown) {
  try { window.sessionStorage.setItem(draftKey(batchId), JSON.stringify(value)); } catch { /* storage full or blocked */ }
}
export function clearDraft(batchId: number) {
  try { window.sessionStorage.removeItem(draftKey(batchId)); } catch { /* ignore */ }
}

/** Typed DT text <-> integer millimes for form fields. */
export function dtText(millimes: number | null | undefined): string {
  if (millimes === null || millimes === undefined) return "";
  return millimes % 1000 === 0 ? String(millimes / 1000) : (millimes / 1000).toFixed(3);
}

export const SOURCE_KIND_LABEL: Record<string, string> = {
  document: "Document",
  delivery_export: "Courier export",
  supplier_export: "Supplier export",
  partner_delivery: "Courier partner records",
  partner_supplier: "Supplier partner records",
};
export const DOC_TYPE_LABEL: Record<string, string> = {
  invoice: "Supplier invoice",
  receipt: "Receipt",
  ledger: "Notebook page",
  delivery_statement: "Courier statement",
  supplier_statement: "Supplier statement",
  attestation: "Statement",
  unknown: "Document",
};
