"use client";

// Compact Financial Progress card: at most three plain-language indicators and one next step,
// rendered from the allowlisted /progress/summary response (no score, percentages or charts).

import Link from "next/link";
import type { ProgressSummary } from "@/lib/api";
import { Card, ErrorBox, Notice, useApi } from "./ui";

const LEVEL_STYLE = {
  not_started: { dot: "bg-slate-300", text: "Not started yet" },
  growing: { dot: "bg-blue-500", text: "Growing" },
  good: { dot: "bg-emerald-600", text: "Good" },
} as const;

export function FinancialProgressCard({ compact = false }: { compact?: boolean }) {
  const { data, error, loading } = useApi<ProgressSummary>("/progress/summary");
  return (
    <Card title="Financial progress"
      actions={compact ? <Link className="text-sm text-emerald-800 underline" href="/merchant/progress">Open</Link> : undefined}>
      <ErrorBox error={error} />
      {loading && <p className="text-sm text-slate-500">Loading…</p>}
      {data && (
        <div className="flex flex-col gap-3">
          <div>
            <p className="text-lg font-semibold text-slate-900">{data.headline}</p>
            <p className="text-sm text-slate-700">{data.explanation}</p>
          </div>
          <ul className="flex flex-col gap-2">
            {data.indicators.map((i) => (
              <li key={i.key} className="flex items-center gap-2 text-sm">
                <span aria-hidden className={`h-2.5 w-2.5 rounded-full ${LEVEL_STYLE[i.level].dot}`} />
                <span className="font-medium text-slate-800">{i.label}:</span>
                <span className="text-slate-700">{i.value_text}</span>
                <span className="sr-only">({LEVEL_STYLE[i.level].text})</span>
              </li>
            ))}
          </ul>
          <div className="rounded border border-emerald-200 bg-emerald-50 p-3">
            <p className="text-xs uppercase tracking-wide text-emerald-800">Next step</p>
            <p className="font-medium text-slate-900">{data.next_step.title}</p>
            <p className="text-sm text-slate-700">{data.next_step.detail}</p>
            <Link className="mt-1 inline-block text-sm font-medium text-emerald-800 underline" href={data.next_step.href}>Go →</Link>
          </div>
          {!compact && data.notices.map((n) => <Notice key={n} tone="amber">{n}</Notice>)}
          <p className="text-xs text-slate-500">{data.disclaimer}</p>
        </div>
      )}
    </Card>
  );
}
