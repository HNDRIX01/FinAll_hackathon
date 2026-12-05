"use client";

// Assessment view shared by the merchant dashboard, the passport page and the institution
// portal. Score and evidence confidence are shown in SEPARATE panels; null is displayed as
// "Not enough evidence", never as 0.

import type { Analytics } from "@/lib/api";
import { DIMENSION_LABELS, STATUS_LABELS, pct, tnd } from "@/lib/format";
import { MonthlyChart, MonthlyTable, SourceBreakdownChart } from "./Charts";
import { Badge, Card, Stat } from "./ui";

export function ScorePanel({ score }: { score: Analytics["score"] }) {
  const complete = score.status === "complete";
  return (
    <Card title="Score complémentaire (complementary score)">
      <div className="flex flex-wrap items-end gap-4">
        <div>
          <div className="text-4xl font-bold text-slate-900">{score.score ?? "—"}<span className="text-base font-normal text-slate-500">{score.score !== null ? " / 100" : ""}</span></div>
          <div className="text-sm text-slate-600">{score.score === null ? "Not enough evidence for a full score (not zero)" : "Supplementary indicator"}</div>
        </div>
        <Badge tone={complete ? "green" : "amber"}>{complete ? "✓" : "⚠"} {STATUS_LABELS[score.status] ?? score.status}</Badge>
      </div>
      <p className="mt-3 text-sm text-slate-800">{score.recommendation}</p>
      {score.reasons.length > 0 && (
        <ul className="mt-2 list-disc pl-5 text-sm text-amber-900">{score.reasons.map((r) => <li key={r}>{r}</li>)}</ul>
      )}
      <div className="mt-4 grid gap-3 md:grid-cols-2">
        {Object.entries(score.subscores).map(([k, s]) => (
          <div key={k} className="rounded border border-slate-200 p-3">
            <div className="flex items-center justify-between">
              <span className="text-sm font-medium text-slate-800">{DIMENSION_LABELS[k] ?? k}</span>
              <span className="text-lg font-semibold">{s.value ?? <span className="text-sm text-amber-800">Not enough evidence</span>}</span>
            </div>
            {s.value !== null && (
              <div className="mt-1 h-1.5 w-full rounded bg-slate-100" aria-hidden>
                <div className="h-1.5 rounded bg-slate-700" style={{ width: `${s.value}%` }} />
              </div>
            )}
            <p className="mt-2 text-xs text-slate-600">{s.explanation}</p>
            {s.missing.length > 0 && (
              <ul className="mt-1 list-disc pl-4 text-xs text-amber-900">{s.missing.map((m) => <li key={m}>Missing: {m}</li>)}</ul>
            )}
          </div>
        ))}
      </div>
      <p className="mt-3 text-xs text-slate-500">Policy {score.policy_version} · weights 35/25/20/20 (provisional, uncalibrated). {score.disclaimer}</p>
    </Card>
  );
}

export function EvidencePanel({ evidence }: { evidence: Analytics["evidence"] }) {
  const rows = [["Income (encaissements)", evidence.income], ["Expenses (décaissements)", evidence.expenses], ["Overall", evidence.overall]] as const;
  return (
    <Card title="Fiabilité des justificatifs (evidence reliability)">
      <table className="w-full text-sm">
        <thead className="text-left text-xs text-slate-500">
          <tr><th className="py-1">Records</th><th>Weighted confidence</th><th>Count-weighted</th><th>Verified coverage</th><th>Verified / total</th></tr>
        </thead>
        <tbody>
          {rows.map(([label, b]) => (
            <tr key={label} className="border-t border-slate-100">
              <td className="py-1 font-medium">{label}<div className="text-xs font-normal text-slate-500">{tnd(b.amount_millimes, { decimals: false })}</div></td>
              <td>{pct(b.weighted_evidence_confidence)}</td>
              <td>{pct(b.count_weighted_confidence)}</td>
              <td>{pct(b.verified_coverage_pct)}</td>
              <td>{b.verified_records} / {b.records}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="mt-2 text-xs text-slate-500">{evidence.basis} Verified coverage measures recorded amounts confirmed by a trusted (simulated) source, not total lifetime activity.</p>
      <h3 className="mt-4 text-sm font-medium text-slate-800">Source breakdown (amount share)</h3>
      <SourceBreakdownChart breakdown={evidence.source_breakdown} />
    </Card>
  );
}

export function AnalyticsView({ a }: { a: Analytics }) {
  const t = a.totals;
  const o = a.obligations;
  return (
    <div className="flex flex-col gap-4">
      <p className="text-sm text-slate-600">Assessment window {a.period.from} → {a.period.to} ({a.period.months} months), obligations as of {a.period.as_of}.</p>
      <div className="grid gap-4 lg:grid-cols-2">
        <ScorePanel score={a.score} />
        <EvidencePanel evidence={a.evidence} />
      </div>
      <div className="grid gap-3 sm:grid-cols-3 lg:grid-cols-6">
        <Stat label="Gross revenue" value={tnd(t.gross_revenue_millimes, { decimals: false })} sub={`refunds ${tnd(t.refunds_millimes, { decimals: false })}`} />
        <Stat label="Cash receipts (net)" value={tnd(t.cash_receipts_millimes, { decimals: false })} sub="payouts net of fees" />
        <Stat label="Operating outflows" value={tnd(t.operating_outflows_millimes, { decimals: false })} />
        <Stat label="Net operating cash" value={tnd(t.net_operating_cash_flow_millimes, { decimals: false })} />
        <Stat label="Delivery fees (netted)" value={tnd(t.delivery_fees_millimes, { decimals: false })} />
        <Stat label="Excluded pending" value={tnd((t.pending_or_unreviewed_excluded_millimes ?? 0) + (t.in_transit_sales_excluded_millimes ?? 0), { decimals: false })} sub="pending / in transit" />
      </div>
      <Card title="Monthly history (encaissements / décaissements)">
        <MonthlyChart monthly={a.monthly} />
        <details className="mt-2">
          <summary className="cursor-pointer text-sm text-slate-700">Table view</summary>
          <MonthlyTable monthly={a.monthly} />
        </details>
      </Card>
      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="Supplier obligations (due in window)">
          <div className="grid grid-cols-2 gap-3">
            <Stat label="Obligations due" value={o.due_in_period} sub={`${o.not_yet_due_count} not yet due (excluded)`} />
            <Stat label="Amount due" value={tnd(o.amount_due_millimes, { decimals: false })} />
            <Stat label="Paid on time" value={tnd(o.paid_on_time_millimes, { decimals: false })} />
            <Stat label="Paid late / unpaid" value={`${tnd(o.paid_late_millimes, { decimals: false })} / ${tnd(o.unpaid_millimes, { decimals: false })}`} />
          </div>
          <p className="mt-2 text-xs text-slate-600">Outstanding accepted payables: {tnd(o.outstanding_accepted_millimes)}. Invoices are payables, not cash expenses; payments are counted once.</p>
          {o.unresolved_references.length > 0 && <p className="mt-1 text-xs text-amber-900">Unresolved: {o.unresolved_references.join(", ")}</p>}
        </Card>
        <Card title="Record states">
          <div className="flex flex-wrap gap-2">
            {Object.entries(a.state_counts).map(([s, n]) => <Badge key={s} tone={s === "accepted" ? "green" : "amber"}>{s}: {n}</Badge>)}
          </div>
          <p className="mt-2 text-xs text-slate-600">Only accepted, deduplicated records feed indicators. Quarantined, pending, duplicate and rejected records stay visible but are excluded.</p>
          {a.seasonal_pattern && (
            <div className="mt-3 text-sm">
              <p className="text-slate-700">{a.seasonal_pattern.note}</p>
              <ul className="mt-1">{Object.entries(a.seasonal_pattern.revenue_by_year_millimes).map(([y, v]) => <li key={y}>{y}: {tnd(v, { decimals: false })}</li>)}</ul>
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
