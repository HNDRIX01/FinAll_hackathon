"use client";

// Sponsor campaign portal: own campaigns, funding caps and AGGREGATE adoption metrics only.
// No individual user data and no financial assessments are reachable from this role.

import { useState } from "react";
import { Shell } from "@/components/Shell";
import { Badge, Button, Card, ErrorBox, Field, Notice, Progress, Stat, inputCls, useApi } from "@/components/ui";
import { api, type Campaign } from "@/lib/api";
import { tnd } from "@/lib/format";

type Metrics = {
  campaign: Campaign;
  missions: { code: string; title: string; enrolled_users: number; completed: number; in_progress: number; reversed: number; eligible_digital_events: number }[];
  rewards: { cash_entries_issued: number; cash_entries_pending: number; unfunded_entries: number; reversed_entries: number };
  budget_utilization_pct: number | null;
  note: string;
};

function MetricsView({ id }: { id: number }) {
  const m = useApi<Metrics>(`/admin/campaigns/${id}/metrics`);
  if (m.error) return <ErrorBox error={m.error} />;
  if (!m.data) return <p className="text-sm text-slate-500">Loading…</p>;
  const c = m.data.campaign;
  return (
    <Card title={`${c.name} — metrics`}>
      <div className="grid gap-3 sm:grid-cols-4">
        <Stat label="Budget" value={tnd(c.budget_cash_millimes, { decimals: false })} />
        <Stat label="Paid" value={tnd(c.issued_cash_millimes, { decimals: false })} />
        <Stat label="Reserved (on hold)" value={tnd(c.reserved_cash_millimes, { decimals: false })} />
        <Stat label="Remaining" value={tnd(c.remaining_cash_millimes, { decimals: false })} />
      </div>
      <div className="mt-3"><Progress value={c.issued_cash_millimes + c.reserved_cash_millimes} max={c.budget_cash_millimes || 1} label="Budget used (millimes)" tone="blue" /></div>
      <p className="mt-2 text-sm">Points issued {c.points_issued} / {c.points_budget} (reversed {c.points_reversed})</p>
      <table className="mt-3 w-full text-sm">
        <thead className="text-left text-xs text-slate-500"><tr><th>Mission</th><th>Enrolled</th><th>In progress</th><th>Completed</th><th>Reversed</th><th>Eligible events</th></tr></thead>
        <tbody>{m.data.missions.map((x) => (
          <tr key={x.code} className="border-t border-slate-100"><td>{x.title}</td><td>{x.enrolled_users}</td><td>{x.in_progress}</td><td>{x.completed}</td><td>{x.reversed}</td><td>{x.eligible_digital_events}</td></tr>
        ))}</tbody>
      </table>
      <p className="mt-2 text-xs text-slate-500">Unfunded entries: {m.data.rewards.unfunded_entries} · reversed: {m.data.rewards.reversed_entries}. {m.data.note}</p>
    </Card>
  );
}

function NewCampaign({ onCreated }: { onCreated: () => void }) {
  const [code, setCode] = useState("DEMO-BILLS");
  const [name, setName] = useState("Bill payers (SYNTHETIC)");
  const [budget, setBudget] = useState("500");
  const [error, setError] = useState<string | null>(null);
  async function create() {
    setError(null);
    try {
      await api("/admin/campaigns", { method: "POST", json: { code, name, budget_cash_millimes: Math.round(Number(budget) * 1000), points_budget: 10000 } });
      onCreated();
    } catch (e) { setError((e as Error).message); }
  }
  return (
    <Card title="New campaign (draft)">
      <div className="flex flex-wrap items-end gap-2">
        <Field label="Code"><input className={`${inputCls} font-mono`} value={code} onChange={(e) => setCode(e.target.value.toUpperCase())} /></Field>
        <Field label="Name"><input className={inputCls} value={name} onChange={(e) => setName(e.target.value)} /></Field>
        <Field label="Cash budget (DT)"><input className={`${inputCls} w-24`} value={budget} onChange={(e) => setBudget(e.target.value)} /></Field>
        <Button onClick={create}>Create</Button>
      </div>
      <p className="mt-1 text-xs text-slate-500">The budget must fit within the uncommitted demo pool. Rewards for new campaigns need mission rules added by the platform team.</p>
      <ErrorBox error={error} />
    </Card>
  );
}

function Campaigns() {
  const list = useApi<{ campaigns: Campaign[]; unallocated_pool_millimes: number; note: string }>("/admin/campaigns");
  const [selected, setSelected] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  async function setStatus(id: number, status: string) {
    setError(null);
    try { await api(`/admin/campaigns/${id}`, { method: "PATCH", json: { status } }); list.reload(); } catch (e) { setError((e as Error).message); }
  }
  return (
    <div className="flex flex-col gap-4">
      {list.data && <Notice tone="gray">{list.data.note} Uncommitted pool: {tnd(list.data.unallocated_pool_millimes)}.</Notice>}
      <ErrorBox error={list.error ?? error} />
      <div className="grid gap-4 lg:grid-cols-3">
        {(list.data?.campaigns ?? []).map((c) => (
          <Card key={c.id} title={c.name} actions={<Badge tone={c.live ? "green" : "gray"}>{c.status}{c.live ? " · live" : ""}</Badge>}>
            <p className="text-sm text-slate-700">{c.description}</p>
            <p className="mt-2 text-sm">Remaining {tnd(c.remaining_cash_millimes, { decimals: false })} of {tnd(c.budget_cash_millimes, { decimals: false })}</p>
            <p className="text-xs text-slate-500">Until {c.ends_at.slice(0, 10)} · {c.target_audience}</p>
            <div className="mt-2 flex flex-wrap gap-2">
              <Button variant="secondary" onClick={() => setSelected(c.id)}>Metrics</Button>
              {c.status === "active" && <Button variant="secondary" onClick={() => setStatus(c.id, "paused")}>Pause</Button>}
              {(c.status === "paused" || c.status === "draft") && <Button variant="secondary" onClick={() => setStatus(c.id, "active")}>Activate</Button>}
            </div>
          </Card>
        ))}
      </div>
      {selected && <MetricsView key={selected} id={selected} />}
      <NewCampaign onCreated={list.reload} />
    </div>
  );
}

export default function SponsorPage() {
  return <Shell role="sponsor" active="/sponsor" title="Campaigns" intro="Your campaign budgets and aggregate results. No individual data.">{() => <Campaigns />}</Shell>;
}
