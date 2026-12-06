"use client";

// One line of the money history: what it was, who with, when, how much, and a status in words when needed.
// Direction is shown by sign, icon and words, never by colour alone. Invoices carry no sign: they are bills,
// not money that left the wallet.

import Link from "next/link";
import type { HistoryItem } from "@/lib/records";
import { itemIcon } from "@/lib/records";
import { formatDate, money } from "@/lib/format";
import { Icon } from "./Icon";

const DISC: Record<HistoryItem["type"], string> = {
  money_in: "bg-success-soft text-success",
  money_out: "bg-slate-100 text-navy",
  savings: "bg-emerald-50 text-teal-ink",
  invoice: "bg-amber-50 text-amber-800",
  receivable: "bg-amber-50 text-amber-800",
  waiting: "bg-slate-100 text-ink-muted",
  other: "bg-slate-100 text-ink-muted",
};

export function statusText(it: HistoryItem): string | null {
  if (!it.status) return null;
  if (it.status.code === "partly_paid" && it.outstanding_millimes) return `Partly paid · ${money(it.outstanding_millimes)} left`;
  return it.status.label;
}

export function amountText(it: HistoryItem): string {
  const sign = it.direction === "in" ? "+" : it.direction === "out" ? "−" : "";
  return `${sign}${money(it.amount_millimes)}`;
}

export function HistoryRow({ it, isNew = false }: { it: HistoryItem; isNew?: boolean }) {
  const main = it.counterparty ?? it.title;
  const second = [it.counterparty ? it.title : it.note, it.parcels ? `${it.parcels} parcel${it.parcels > 1 ? "s" : ""}` : null, formatDate(it.date)]
    .filter(Boolean).join(" · ");
  const status = statusText(it);
  const href = it.event_id ? `/merchant/records/item#${it.event_id}` : "/merchant/save";
  const amountCls = it.direction === "in" ? "text-success" : it.type === "waiting" || it.type === "other" ? "text-ink-muted" : "text-ink";
  return (
    <li className={isNew ? "bg-emerald-50/70" : undefined}>
      <Link href={href} className="flex min-h-16 items-center gap-3 px-4 py-3 no-underline transition-colors duration-150 hover:bg-[#f5f2e2]">
        <span className={`grid h-10 w-10 shrink-0 place-items-center rounded-full ${DISC[it.type]}`}>
          <Icon name={itemIcon(it)} size={19} />
        </span>
        <span className="min-w-0 flex-1">
          <span className="flex flex-wrap items-center gap-x-2">
            <span className="min-w-0 truncate font-bold text-ink">{main}</span>
            {isNew && <span className="rounded-full bg-navy px-2 text-[0.8125rem] font-bold text-ivory">New</span>}
          </span>
          <span className="block truncate text-sm text-ink-muted">{second}</span>
          {status && (
            <span className={`mt-0.5 inline-flex items-center gap-1 text-sm font-semibold ${it.status?.tone === "attention" ? "text-amber-800" : it.status?.tone === "good" ? "text-success" : "text-ink-muted"}`}>
              <Icon name={it.status?.tone === "attention" ? "alert" : it.status?.tone === "good" ? "check" : "clock"} size={14} strokeWidth={2} />{status}
            </span>
          )}
        </span>
        <span className="flex shrink-0 flex-col items-end">
          <span className={`amount whitespace-nowrap font-bold ${amountCls}`}>{amountText(it)}</span>
          {it.type === "invoice" && <span className="text-[0.8125rem] text-ink-muted">Bill</span>}
          {it.type === "receivable" && <span className="text-[0.8125rem] text-ink-muted">Owed to you</span>}
          {it.type === "savings" && <span className="text-[0.8125rem] text-ink-muted">Savings</span>}
        </span>
      </Link>
    </li>
  );
}

const MONTH = new Intl.DateTimeFormat("en-GB", { month: "long", year: "numeric", timeZone: "UTC" });

/** Group lines by calendar month, newest first (the API already sorts them). */
export function byMonth(items: HistoryItem[]): { key: string; label: string; items: HistoryItem[] }[] {
  const out: { key: string; label: string; items: HistoryItem[] }[] = [];
  for (const it of items) {
    const key = it.date.slice(0, 7);
    let g = out.find((x) => x.key === key);
    if (!g) {
      g = { key, label: MONTH.format(new Date(`${key}-01T00:00:00Z`)), items: [] };
      out.push(g);
    }
    g.items.push(it);
  }
  return out;
}
