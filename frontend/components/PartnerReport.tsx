"use client";

// Consent-scoped partner report: renders only the sections the applicant approved, reusing the
// Phase 1 score, evidence and history components. Internal review details are never present.

import type { Analytics } from "@/lib/api";
import { tnd } from "@/lib/format";
import { EvidencePanel, ScorePanel } from "./Assessment";
import { MonthlyChart, MonthlyTable } from "./Charts";
import { Badge, Card, Notice, Stat } from "./ui";

/* eslint-disable @typescript-eslint/no-explicit-any */
export type PartnerReport = {
  report_type: string;
  applicant: { merchant_ref: string; display_name: string; sector: string; synthetic_demo_profile: boolean };
  snapshot: { id: number; version: number; generated_at: string; period: Analytics["period"]; payload_sha256: string };
  authorized_scope: { item: string; label: string }[];
  purpose: string;
  access_expires_at: string;
  review_status: { open_items: number; material_open_items: number; note: string };
  labels: { contains_simulated_data: boolean; simulated_sources: string };
  limitations: string[];
  notice: string;
  score?: any;
  evidence?: Analytics["evidence"];
  history?: { monthly: Analytics["monthly"]; totals: Record<string, number> };
  obligations?: Record<string, number>;
};

export function PartnerReportView({ r }: { r: PartnerReport }) {
  return (
    <div className="flex flex-col gap-4">
      <Notice tone="blue">{r.notice}</Notice>
      <p className="text-sm text-slate-700">
        <b>{r.applicant.display_name}</b> ({r.applicant.merchant_ref}) · {r.applicant.sector.replaceAll("_", " ")} · period {r.snapshot.period.from} → {r.snapshot.period.to} · snapshot v{r.snapshot.version}
      </p>
      <p className="font-mono text-xs text-slate-500">SHA-256 {r.snapshot.payload_sha256} · generated {r.snapshot.generated_at} · access until {r.access_expires_at.slice(0, 10)}</p>
      <div className="flex flex-wrap gap-1">{r.authorized_scope.map((s) => <Badge key={s.item} tone="violet">{s.label}</Badge>)}</div>
      <p className="text-sm"><span className="text-slate-500">Stated purpose:</span> {r.purpose}</p>
      {r.labels.contains_simulated_data && <Notice tone="amber">{r.labels.simulated_sources}</Notice>}
      <div className="grid gap-4 lg:grid-cols-2">
        {r.score && <ScorePanel score={{ ...r.score, open_flags: { total: r.review_status.open_items, material: r.review_status.material_open_items } }} />}
        {r.evidence && <EvidencePanel evidence={r.evidence} />}
      </div>
      {r.history && (
        <Card title="Monthly history">
          <div className="mb-3 grid gap-3 sm:grid-cols-4">
            <Stat label="Gross revenue" value={tnd(r.history.totals.gross_revenue_millimes, { decimals: false })} />
            <Stat label="Cash receipts" value={tnd(r.history.totals.cash_receipts_millimes, { decimals: false })} />
            <Stat label="Operating outflows" value={tnd(r.history.totals.operating_outflows_millimes, { decimals: false })} />
            <Stat label="Net operating cash" value={tnd(r.history.totals.net_operating_cash_flow_millimes, { decimals: false })} />
          </div>
          <MonthlyChart monthly={r.history.monthly} />
          <details className="mt-2"><summary className="cursor-pointer text-sm">Table view</summary><MonthlyTable monthly={r.history.monthly} /></details>
        </Card>
      )}
      {r.obligations && (
        <Card title="Obligations (totals only)">
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <Stat label="Due in period" value={r.obligations.due_in_period} />
            <Stat label="Fully on time" value={r.obligations.fully_on_time_count} />
            <Stat label="Paid on time" value={tnd(r.obligations.paid_on_time_millimes, { decimals: false })} />
            <Stat label="Unpaid" value={tnd(r.obligations.unpaid_millimes, { decimals: false })} />
          </div>
        </Card>
      )}
      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="Review status"><p className="text-sm">{r.review_status.note}</p></Card>
        <Card title="Limitations"><ul className="list-disc pl-5 text-sm">{r.limitations.map((l) => <li key={l}>{l}</li>)}</ul></Card>
      </div>
    </div>
  );
}
