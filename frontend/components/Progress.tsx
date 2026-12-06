"use client";

// Financial Progress: at most three plain-language indicators and one next step, rendered from the
// allowlisted /progress/summary response (no score, percentages or charts).

import Link from "next/link";
import type { ProgressSummary } from "@/lib/api";
import { Icon } from "./Icon";
import { ErrorBox, Loading, MoreLink, Notice, buttonCls, useApi } from "./ui";

const LEVEL = {
  not_started: { dot: "bg-slate-300", text: "Not started yet" },
  growing: { dot: "bg-slate-teal", text: "Growing" },
  good: { dot: "bg-success", text: "Good" },
} as const;

function Indicators({ data }: { data: ProgressSummary }) {
  return (
    <dl className="flex flex-col divide-y divide-emerald-200/70">
      {data.indicators.map((i) => (
        <div key={i.key} className="flex items-center gap-3 py-2">
          <span aria-hidden className={`h-2.5 w-2.5 shrink-0 rounded-full ${LEVEL[i.level].dot}`} />
          <dt className="min-w-0 flex-1 text-[0.9375rem] text-ink-muted">{i.label}</dt>
          <dd className="text-right text-[0.9375rem] font-bold text-ink">
            {i.value_text}<span className="sr-only"> ({LEVEL[i.level].text})</span>
          </dd>
        </div>
      ))}
    </dl>
  );
}

/** Compact (Home) shows the status and indicators; the next step lives in the wallet stub instead. */
export function FinancialProgressCard({ compact = false }: { compact?: boolean }) {
  const { data, error, loading, reload } = useApi<ProgressSummary>("/progress/summary");
  return (
    <section aria-labelledby="fp-title" className="rounded-2xl border border-emerald-200 bg-emerald-50/70 p-4 sm:p-5">
      <div className="mb-1 flex items-center justify-between gap-2">
        <h2 id="fp-title" className="flex items-center gap-2 text-lg font-bold text-navy"><Icon name="progress" size={20} />Financial progress</h2>
        {compact && <MoreLink href="/merchant/progress">Open</MoreLink>}
      </div>
      <ErrorBox error={error} onRetry={reload} />
      {loading && <Loading label="Loading financial progress" />}
      {data && (
        <div className="flex flex-col gap-3">
          <div>
            <p className="text-[1.0625rem] font-bold text-ink">{data.headline}</p>
            {!compact && <p className="mt-0.5 text-[0.9375rem] text-ink-muted">{data.explanation}</p>}
          </div>
          <Indicators data={data} />
          {!compact && (
            <div className="rounded-xl border border-line bg-paper p-4">
              <p className="text-sm font-bold text-teal-ink">Your next step</p>
              <p className="mt-0.5 text-[1.0625rem] font-bold text-ink">{data.next_step.title}</p>
              <p className="text-[0.9375rem] text-ink-muted">{data.next_step.detail}</p>
              <Link className={buttonCls("primary", "md", "mt-3 no-underline")} href={data.next_step.href}>{data.next_step.title}</Link>
            </div>
          )}
          {!compact && data.notices.map((n) => <Notice key={n} tone="amber">{n}</Notice>)}
          <p className="text-sm text-ink-muted">{data.disclaimer}</p>
        </div>
      )}
    </section>
  );
}
