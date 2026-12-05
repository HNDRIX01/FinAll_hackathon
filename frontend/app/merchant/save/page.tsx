"use client";

// Inclusion Save (SIMULATED compte épargne): pick an affordable monthly amount, move money between
// spendable and savings, withdraw any time. Milestone bonuses and the sponsor match are explained.

import { useState } from "react";
import { Shell } from "@/components/Shell";
import { Badge, Button, Card, ErrorBox, Field, Notice, Progress, inputCls, useApi } from "@/components/ui";
import { api, postIdem, type Goal } from "@/lib/api";
import { tnd } from "@/lib/format";

type GoalsOut = { goals: Goal[]; spendable_millimes: number; suggested_monthly_millimes: number[]; demo_date: string };

function dtToMillimes(v: string): number | null {
  const n = Number(v.replace(",", "."));
  return Number.isFinite(n) && n > 0 ? Math.round(n * 1000) : null;
}

function NewGoal({ suggested, onCreated }: { suggested: number[]; onCreated: () => void }) {
  const [monthly, setMonthly] = useState(String((suggested[0] ?? 10000) / 1000));
  const [months, setMonths] = useState("12");
  const [purpose, setPurpose] = useState("");
  const [affordable, setAffordable] = useState(false);
  const [match, setMatch] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const m = dtToMillimes(monthly);
  async function create() {
    setError(null);
    try {
      await api("/savings/goals", { method: "POST", json: { purpose, monthly_target_millimes: m, duration_months: Number(months), affordability_confirmed: affordable, join_match: match } });
      onCreated();
    } catch (e) { setError((e as Error).message); }
  }
  return (
    <Card title="Start a savings goal">
      <div className="flex flex-col gap-3">
        <div>
          <p className="mb-1 text-sm font-medium text-slate-700">How much can you keep aside each month?</p>
          <div className="flex flex-wrap gap-2">
            {suggested.map((s) => (
              <button key={s} onClick={() => setMonthly(String(s / 1000))} aria-pressed={m === s}
                className={`rounded-full border px-3 py-1 text-sm ${m === s ? "border-emerald-700 bg-emerald-50" : "border-slate-300"}`}>{s / 1000} DT</button>
            ))}
            <input aria-label="Other amount in DT" inputMode="decimal" className={`${inputCls} w-24`} value={monthly} onChange={(e) => setMonthly(e.target.value)} />
          </div>
        </div>
        <div className="flex flex-wrap gap-3">
          <Field label="For how many months?"><input inputMode="numeric" className={`${inputCls} w-20`} value={months} onChange={(e) => setMonths(e.target.value.replace(/\D/g, ""))} /></Field>
          <Field label="What is it for? (optional)"><input className={inputCls} maxLength={120} value={purpose} onChange={(e) => setPurpose(e.target.value)} placeholder="Emergency fund" /></Field>
        </div>
        <label className="flex items-start gap-2 text-sm">
          <input type="checkbox" checked={affordable} onChange={(e) => setAffordable(e.target.checked)} />
          <span>I can afford this amount every month without missing essentials (food, rent, bills).</span>
        </label>
        <label className="flex items-start gap-2 text-sm">
          <input type="checkbox" checked={match} onChange={(e) => setMatch(e.target.checked)} />
          <span>Add the sponsor match: +5% of new savings kept at least 7 days (up to 60 DT).</span>
        </label>
        <Notice tone="gray">No interest and no guaranteed return. You can withdraw any time with no fee; rewards already paid are kept. Simulated money.</Notice>
        <ErrorBox error={error} />
        <Button disabled={!m || !affordable || !Number(months)} onClick={create}>Start saving</Button>
      </div>
    </Card>
  );
}

function GoalCard({ g, onChange }: { g: Goal; onChange: () => void }) {
  const [amount, setAmount] = useState(String(g.current_period.remaining_to_target_millimes / 1000 || g.monthly_target_millimes / 1000));
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const m = dtToMillimes(amount);
  async function run(fn: () => Promise<unknown>) {
    setBusy(true); setError(null);
    try { await fn(); onChange(); } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  }
  const open = g.status === "active" || g.status === "paused";
  return (
    <Card title={g.purpose} actions={<Badge tone={g.status === "completed" ? "green" : g.status === "paused" ? "gray" : "blue"}>{g.status}</Badge>}>
      <div className="grid gap-3 sm:grid-cols-3">
        <div><p className="text-xs uppercase text-slate-500">Saved</p><p className="text-2xl font-bold">{tnd(g.balance_millimes)}</p></div>
        <div><p className="text-xs uppercase text-slate-500">Plan</p><p className="text-sm">{tnd(g.monthly_target_millimes)} × {g.duration_months} months</p></div>
        <div><p className="text-xs uppercase text-slate-500">This month</p>
          <p className="text-sm">{g.current_period.remaining_to_target_millimes > 0 ? `${tnd(g.current_period.remaining_to_target_millimes)} to go` : "Monthly amount reached ✓"}</p>
          <p className="text-xs text-slate-500">until {g.current_period.ends}</p></div>
      </div>
      <div className="mt-3"><Progress value={g.qualifying_months} max={g.duration_months} label="Months completed" /></div>
      <div className="mt-3 flex flex-wrap gap-2 text-xs">
        {g.milestones.map((ms) => (
          <Badge key={ms.months} tone={ms.reached ? "green" : "gray"}>{ms.reached ? "✓ " : ""}{ms.months} mo · +{tnd(ms.bonus_millimes)}</Badge>
        ))}
        {g.sponsor_match.enabled && <Badge tone="violet">Sponsor match {tnd(g.sponsor_match.matched_total_millimes)} / {tnd(g.sponsor_match.cap_millimes)}</Badge>}
      </div>
      {open && (
        <div className="mt-3 flex flex-wrap items-end gap-2">
          <Field label="Amount (DT)"><input inputMode="decimal" className={`${inputCls} w-28`} value={amount} onChange={(e) => setAmount(e.target.value)} /></Field>
          <Button disabled={busy || !m} onClick={() => run(() => postIdem(`/savings/goals/${g.id}/deposit`, { amount_millimes: m }))}>Add to savings</Button>
          <Button variant="secondary" disabled={busy || !m} onClick={() => run(() => postIdem(`/savings/goals/${g.id}/withdraw`, { amount_millimes: m }))}>Withdraw</Button>
          {g.status === "active"
            ? <Button variant="secondary" disabled={busy} onClick={() => run(() => api(`/savings/goals/${g.id}/pause`, { method: "POST" }))}>Pause</Button>
            : <Button variant="secondary" disabled={busy} onClick={() => run(() => api(`/savings/goals/${g.id}/resume`, { method: "POST" }))}>Resume</Button>}
          {!g.sponsor_match.enabled && <Button variant="secondary" disabled={busy} onClick={() => run(() => api(`/savings/goals/${g.id}/match`, { method: "POST" }))}>Add sponsor match</Button>}
        </div>
      )}
      {g.status === "completed" && g.balance_millimes > 0 && (
        <div className="mt-3 flex items-end gap-2">
          <Field label="Withdraw (DT)"><input inputMode="decimal" className={`${inputCls} w-28`} value={amount} onChange={(e) => setAmount(e.target.value)} /></Field>
          <Button variant="secondary" disabled={busy || !m} onClick={() => run(() => postIdem(`/savings/goals/${g.id}/withdraw`, { amount_millimes: m }))}>Withdraw</Button>
        </div>
      )}
      <ErrorBox error={error} />
      <p className="mt-2 text-xs text-slate-600">{g.policy}</p>
      {g.periods.length > 0 && (
        <details className="mt-2 text-sm">
          <summary className="cursor-pointer text-slate-700">Month by month</summary>
          <ul className="mt-1 flex flex-col gap-1">
            {g.periods.map((p) => (
              <li key={p.index} className="text-xs">
                <b>Month {p.index}</b> ({p.start} → {p.end}): {p.qualified ? "✓ counted" : "not counted"}
                {p.milestone ? ` · milestone ${p.milestone}` : ""}{p.match_millimes ? ` · match +${tnd(p.match_millimes)}` : ""} — <span className="text-slate-600">{p.explanation}</span>
              </li>
            ))}
          </ul>
        </details>
      )}
    </Card>
  );
}

function Save() {
  const { data, error, reload } = useApi<GoalsOut>("/savings/goals");
  const open = (data?.goals ?? []).filter((g) => g.status === "active" || g.status === "paused");
  return (
    <div className="flex flex-col gap-4">
      <ErrorBox error={error} />
      {data && <p className="text-sm text-slate-700">Available to spend: <b>{tnd(data.spendable_millimes)}</b> · demo date {data.demo_date}</p>}
      <div className="grid gap-4 lg:grid-cols-2">
        {(data?.goals ?? []).map((g) => <GoalCard key={g.id} g={g} onChange={reload} />)}
        {data && open.length < 3 && <NewGoal suggested={data.suggested_monthly_millimes} onCreated={reload} />}
      </div>
    </div>
  );
}

export default function SavePage() {
  return <Shell role="merchant" active="/merchant/save">{() => <Save />}</Shell>;
}
