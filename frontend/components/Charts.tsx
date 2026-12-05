"use client";

// Charts follow the dataviz method: one TND axis, fixed categorical order (validated palette
// slots 1-3), 2px lines, legend + crosshair tooltip, and a table view as the accessible
// alternative (series colors sit below 3:1 contrast, so the table is the required relief).

import {
  Bar, BarChart, CartesianGrid, LabelList, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
import type { Analytics } from "@/lib/api";
import { TIER_LABELS, tnd, tndShort } from "@/lib/format";

const SERIES = [
  { key: "gross_revenue", label: "Gross documented revenue", color: "#257de0" },
  { key: "operating_outflows", label: "Operating cash outflows", color: "#f47230" },
  { key: "cash_receipts", label: "Cash receipts (net)", color: "#00b894" },
] as const;

export function MonthlyChart({ monthly }: { monthly: Analytics["monthly"] }) {
  const data = monthly.map((m) => ({
    month: m.month,
    gross_revenue: tndShort(m.gross_revenue_millimes),
    operating_outflows: tndShort(m.operating_outflows_millimes),
    cash_receipts: tndShort(m.cash_receipts_millimes),
    unknown: m.sales_coverage === "unknown",
  }));
  return (
    <div className="h-72 w-full" role="img" aria-label="Monthly revenue, cash receipts and outflows in TND">
      <ResponsiveContainer>
        <LineChart data={data} margin={{ top: 8, right: 16, bottom: 4, left: 8 }}>
          <CartesianGrid stroke="#e5e7eb" vertical={false} />
          <XAxis dataKey="month" tick={{ fontSize: 11, fill: "#666" }} tickLine={false} axisLine={{ stroke: "#d1d5db" }} />
          <YAxis tick={{ fontSize: 11, fill: "#666" }} tickLine={false} axisLine={false} width={60}
            tickFormatter={(v: number) => `${v.toLocaleString("fr-FR")}`} label={{ value: "TND", angle: -90, position: "insideLeft", fontSize: 11, fill: "#666" }} />
          <Tooltip
            formatter={(v, name) => [`${Number(v).toLocaleString("fr-FR")} TND`, name]}
            labelFormatter={(l, payload) => (payload?.[0]?.payload?.unknown ? `${l} — sales coverage unknown` : String(l))}
            contentStyle={{ fontSize: 12 }}
          />
          <Legend wrapperStyle={{ fontSize: 12 }} />
          {SERIES.map((s) => (
            <Line key={s.key} type="monotone" dataKey={s.key} name={s.label} stroke={s.color} strokeWidth={2}
              dot={false} activeDot={{ r: 5, strokeWidth: 2, stroke: "#fff" }} isAnimationActive={false} />
          ))}
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}

export function SourceBreakdownChart({ breakdown }: { breakdown: Analytics["evidence"]["source_breakdown"] }) {
  const data = Object.entries(breakdown)
    .map(([tier, b]) => ({ tier: TIER_LABELS[tier] ?? tier, amount: tndShort(b.amount_millimes), share: b.share_pct ?? 0, records: b.records }))
    .sort((a, b) => b.amount - a.amount);
  if (!data.length) return <p className="text-sm text-slate-500">No accepted cash records in this period.</p>;
  return (
    <div className="w-full" style={{ height: 40 + data.length * 34 }} role="img" aria-label="Cash records by evidence source tier">
      <ResponsiveContainer>
        <BarChart data={data} layout="vertical" margin={{ top: 4, right: 64, bottom: 4, left: 8 }}>
          <XAxis type="number" hide />
          <YAxis type="category" dataKey="tier" width={210} tick={{ fontSize: 11, fill: "#444" }} tickLine={false} axisLine={false} />
          <Tooltip formatter={(v, _n, p) => [`${Number(v).toLocaleString("fr-FR")} TND · ${p.payload.records} records`, "Amount"]}
            contentStyle={{ fontSize: 12 }} cursor={{ fill: "#f1f5f9" }} />
          <Bar dataKey="amount" fill="#257de0" radius={[0, 4, 4, 0]} barSize={18} isAnimationActive={false}>
            <LabelList dataKey="share" position="right" formatter={(v) => `${Number(v).toFixed(1)}%`} style={{ fontSize: 11, fill: "#333" }} />
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

export function MonthlyTable({ monthly }: { monthly: Analytics["monthly"] }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-xs">
        <thead className="text-left text-slate-500">
          <tr>
            <th className="py-1 pr-2">Month</th><th className="pr-2">Gross revenue</th><th className="pr-2">Encaissements (net)</th>
            <th className="pr-2">Décaissements</th><th className="pr-2">Net cash flow</th><th className="pr-2">Purchases (invoiced)</th>
            <th className="pr-2">Sales coverage</th><th>Expense coverage</th>
          </tr>
        </thead>
        <tbody>
          {monthly.map((m) => (
            <tr key={m.month} className="border-t border-slate-100">
              <td className="py-1 pr-2 font-medium">{m.month}</td>
              <td className="pr-2">{tnd(m.gross_revenue_millimes, { decimals: false })}</td>
              <td className="pr-2">{tnd(m.cash_receipts_millimes, { decimals: false })}</td>
              <td className="pr-2">{tnd(m.operating_outflows_millimes, { decimals: false })}</td>
              <td className="pr-2">{tnd(m.net_operating_cash_flow_millimes, { decimals: false })}</td>
              <td className="pr-2">{tnd(m.documented_purchases_millimes, { decimals: false })}</td>
              <td className={`pr-2 ${m.sales_coverage === "unknown" ? "text-amber-700" : ""}`}>{m.sales_coverage === "unknown" ? "⚠ unknown" : "known"}</td>
              <td className={m.expenses_coverage === "unknown" ? "text-amber-700" : ""}>{m.expenses_coverage === "unknown" ? "⚠ unknown" : "known"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
