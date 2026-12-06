"use client";

// History: everything recorded, newest first, grouped by month (D40). One objective: find a record.
// Adding a document is the page's one primary action; everything technical lives one level deeper.

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { byMonth, HistoryRow } from "@/components/History";
import { Icon } from "@/components/Icon";
import { Shell } from "@/components/Shell";
import { Button, ButtonLink, EmptyState, ErrorBox, Field, Loading, inputCls, useApi } from "@/components/ui";
import { api } from "@/lib/api";
import type { HistoryItem, HistoryPage, HistoryView } from "@/lib/records";
import { useHashNumber } from "@/lib/records";

const VIEWS: { id: HistoryView; label: string }[] = [
  { id: "all", label: "All" },
  { id: "in", label: "Money in" },
  { id: "out", label: "Money out" },
  { id: "documents", label: "Bills and documents" },
  { id: "savings", label: "Savings" },
];
const PAGE = 50;

function Added({ batchId }: { batchId: number }) {
  const { data, error } = useApi<HistoryPage>(`/history?batch=${batchId}&limit=20`);
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => { if (data) ref.current?.focus(); }, [data]);
  if (error) return null;
  if (!data) return <Loading label="Loading what you added" />;
  return (
    <div ref={ref} tabIndex={-1} role="status" className="settle-in rounded-2xl border border-success-line bg-success-soft p-4 focus:outline-none sm:p-5">
      <p className="flex items-center gap-2 text-lg font-bold text-success"><Icon name="check" size={22} strokeWidth={2.2} />Saved to your history</p>
      {data.items.length > 0 ? (
        <>
          <p className="mt-1 text-[0.9375rem] text-ink">{data.items.length === 1 ? "This record was added:" : `${data.items.length} records were added:`}</p>
          <ul className="mt-2 divide-y divide-line overflow-hidden rounded-xl border border-line bg-paper">
            {data.items.slice(0, 5).map((it) => <HistoryRow key={it.id} it={it} isNew />)}
          </ul>
          {data.total > 5 && <p className="mt-1 text-sm text-ink-muted">and {data.total - 5} more, marked “New” below.</p>}
        </>
      ) : (
        <p className="mt-1 text-[0.9375rem] text-ink">Your document was saved. It did not add new money records (for example, it was already in your history).</p>
      )}
      <div className="mt-3 flex flex-wrap gap-2">
        <ButtonLink href="/merchant/records/add" variant="secondary" size="sm"><Icon name="plus" size={16} />Add another document</ButtonLink>
      </div>
    </div>
  );
}

function History() {
  const added = useHashNumber("added-");
  const [view, setView] = useState<HistoryView>("all");
  const [filters, setFilters] = useState({ q: "", from: "", to: "" });
  const [applied, setApplied] = useState(filters);
  const [result, setResult] = useState<{ key: string; items: HistoryItem[]; total: number; error: string | null } | null>(null);
  const [loadingMore, setLoadingMore] = useState(false);
  const [tick, setTick] = useState(0);

  const query = (offset: number) => {
    const qs = new URLSearchParams({ view, limit: String(PAGE), offset: String(offset) });
    if (applied.q.trim()) qs.set("q", applied.q.trim());
    if (applied.from) qs.set("from", applied.from);
    if (applied.to) qs.set("to", applied.to);
    return `/history?${qs}`;
  };
  const key = `${query(0)}|${tick}`;

  useEffect(() => {
    let cancelled = false;
    api<HistoryPage>(query(0))
      .then((p) => { if (!cancelled) setResult({ key, items: p.items, total: p.total, error: null }); })
      .catch((e: Error) => { if (!cancelled) setResult({ key, items: [], total: 0, error: e.message }); });
    return () => { cancelled = true; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);

  const current = result?.key === key ? result : null;
  const state: "loading" | "ready" | "error" = !current ? "loading" : current.error ? "error" : "ready";
  const items = current?.items ?? [];
  const total = current?.total ?? 0;
  const error = current?.error ?? null;

  async function more() {
    setLoadingMore(true);
    try {
      const p = await api<HistoryPage>(query(items.length));
      setResult({ key, items: [...items, ...p.items], total: p.total, error: null });
    } catch (e) {
      setResult({ key, items, total, error: (e as Error).message });
    } finally {
      setLoadingMore(false);
    }
  }
  const filtered = view !== "all" || applied.q || applied.from || applied.to;
  const groups = byMonth(items);

  return (
    <div className="flex flex-col gap-6">
      {added ? <Added batchId={added} /> : null}

      <div className="flex flex-col gap-3">
        <div role="group" aria-label="Show" className="flex flex-wrap gap-2">
          {VIEWS.map((v) => (
            <button key={v.id} type="button" aria-pressed={view === v.id} onClick={() => setView(v.id)}
              className={`min-h-11 shrink-0 rounded-full border px-4 text-[0.9375rem] font-bold transition-colors duration-150 ${view === v.id ? "border-navy bg-navy text-ivory" : "border-slate-300 bg-paper text-ink hover:border-slate-400"}`}>
              {v.label}
            </button>
          ))}
        </div>
        <details className="group">
          <summary className="inline-flex min-h-10 items-center gap-1 text-[0.9375rem] font-bold text-teal-ink">
            <Icon name="search" size={17} />Search and dates<Icon name="chevronDown" size={16} className="transition-transform duration-150 group-open:rotate-180" />
          </summary>
          <form className="mt-2 grid grid-cols-1 gap-3 rounded-2xl border border-line bg-paper p-4 sm:grid-cols-[1fr_auto_auto_auto] sm:items-end"
            onSubmit={(e) => { e.preventDefault(); setApplied(filters); }}>
            <Field label="Name or word"><input className={inputCls} name="q" value={filters.q} autoComplete="off" placeholder="For example, Imprimerie" onChange={(e) => setFilters({ ...filters, q: e.target.value })} /></Field>
            <Field label="From"><input type="date" className={inputCls} name="from" value={filters.from} onChange={(e) => setFilters({ ...filters, from: e.target.value })} /></Field>
            <Field label="To"><input type="date" className={inputCls} name="to" value={filters.to} onChange={(e) => setFilters({ ...filters, to: e.target.value })} /></Field>
            <div className="flex gap-2">
              <Button type="submit" variant="primary">Show</Button>
              {(applied.q || applied.from || applied.to) && (
                <Button variant="quiet" onClick={() => { const empty = { q: "", from: "", to: "" }; setFilters(empty); setApplied(empty); }}>Clear</Button>
              )}
            </div>
          </form>
        </details>
      </div>

      <section aria-labelledby="list-title" aria-busy={state === "loading"}>
        <h2 id="list-title" className="sr-only">Records</h2>
        {state === "error" && <ErrorBox error={error ? "We could not load your history." : null} onRetry={() => setTick((t) => t + 1)} />}
        {state === "loading" && <Loading label="Loading your history" />}
        {state === "ready" && items.length === 0 && (
          filtered ? (
            <EmptyState icon="search" title="Nothing matches">Try another filter, or clear the search and dates.</EmptyState>
          ) : (
            <EmptyState icon="history" title="No records yet"
              action={<ButtonLink href="/merchant/records/new" variant="primary" size="sm"><Icon name="plus" size={16} />Add activity</ButtonLink>}>
              Payments you make here appear automatically. Speak about your day, or add receipts, invoices or notebook pages.
            </EmptyState>
          )
        )}
        <div className="flex flex-col gap-5">
          {groups.map((g) => (
            <div key={g.key}>
              <h3 className="mb-2 text-[0.9375rem] font-bold text-ink-muted">{g.label}</h3>
              <ul className="divide-y divide-line overflow-hidden rounded-2xl border border-line bg-paper">
                {g.items.map((it) => <HistoryRow key={it.id} it={it} isNew={!!added && it.batch_ids.includes(added)} />)}
              </ul>
            </div>
          ))}
        </div>
        {items.length > 0 && (
          <div className="mt-4 flex flex-wrap items-center gap-3">
            <p className="text-sm text-ink-muted" aria-live="polite">Showing {items.length} of {total}</p>
            {items.length < total && <Button variant="secondary" onClick={more} disabled={loadingMore}>{loadingMore ? "Loading…" : "Show more"}</Button>}
          </div>
        )}
      </section>

      <nav aria-label="Related" className="flex flex-col gap-1 border-t border-line pt-4 text-[0.9375rem]">
        <Link href="/merchant/progress" className="inline-flex min-h-10 items-center gap-2 font-bold text-teal-ink"><Icon name="progress" size={18} />Your financial progress</Link>
        <Link href="/merchant/reviews" className="inline-flex min-h-10 items-center gap-2 font-bold text-teal-ink"><Icon name="alert" size={18} />Records to check</Link>
        <Link href="/merchant/sources" className="inline-flex min-h-10 items-center gap-2 font-bold text-teal-ink"><Icon name="truck" size={18} />Partner connections and missing months</Link>
      </nav>
    </div>
  );
}

export default function RecordsPage() {
  return (
    <Shell role="merchant" active="/merchant/records" title="History" intro="Money in and out, bills and savings, newest first."
      actions={<ButtonLink href="/merchant/records/new" variant="cta"><Icon name="plus" size={18} strokeWidth={2} />Add activity</ButtonLink>}>
      {() => <History />}
    </Shell>
  );
}
