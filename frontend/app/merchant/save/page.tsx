"use client";

// Inclusion Save (SIMULATED compte épargne): choose an affordable monthly amount, move money between
// spendable and savings, withdraw any time. Milestone bonuses and the sponsor match are shown as they apply.

import Link from "next/link";
import { useRef, useState } from "react";
import { Icon } from "@/components/Icon";
import { Shell } from "@/components/Shell";
import { Amount, Badge, Button, EmptyState, ErrorBox, Field, Loading, Notice, Progress, inputCls, useApi } from "@/components/ui";
import { api, postIdem, type Goal } from "@/lib/api";
import { formatDate, money, parseDt } from "@/lib/format";

type GoalsOut = { goals: Goal[]; spendable_millimes: number; suggested_monthly_millimes: number[]; demo_date: string };

const STATUS: Record<string, { label: string; tone: "blue" | "gray" | "green" }> = {
  active: { label: "Saving", tone: "blue" },
  paused: { label: "Paused", tone: "gray" },
  completed: { label: "Completed", tone: "green" },
};

function NewGoal({ suggested, onCreated, emphasis }: { suggested: number[]; onCreated: (purpose: string) => void; emphasis: boolean }) {
  const [monthly, setMonthly] = useState(String((suggested[0] ?? 10000) / 1000));
  const [months, setMonths] = useState("12");
  const [purpose, setPurpose] = useState("");
  const [affordable, setAffordable] = useState(false);
  const [match, setMatch] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [check, setCheck] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const m = parseDt(monthly);
  async function create() {
    if (!m) { setCheck("Enter a monthly amount, for example 20."); return; }
    if (!Number(months)) { setCheck("Enter how many months, for example 12."); return; }
    if (!affordable) { setCheck("Tick the box to confirm you can afford this amount every month."); return; }
    setCheck(null); setError(null); setBusy(true);
    try {
      await api("/savings/goals", { method: "POST", json: { purpose, monthly_target_millimes: m, duration_months: Number(months), affordability_confirmed: affordable, join_match: match } });
      onCreated(purpose || "Your goal");
    } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  }
  return (
    <section aria-labelledby="new-goal" className="rounded-2xl border border-line bg-paper p-4 sm:p-5">
      <h2 id="new-goal" className="text-lg font-bold text-navy">Start a savings goal</h2>
      <form noValidate onSubmit={(e) => { e.preventDefault(); create(); }} className="mt-3 flex flex-col gap-4">
        <fieldset>
          <legend className="mb-1.5 text-[0.9375rem] font-bold text-ink">How much can you keep aside each month?</legend>
          <div className="flex flex-wrap gap-2">
            {suggested.map((s) => (
              <button key={s} type="button" onClick={() => setMonthly(String(s / 1000))} aria-pressed={m === s}
                className={`amount min-h-11 rounded-full border px-4 font-bold transition-colors duration-150 ${m === s ? "border-navy bg-navy text-ivory" : "border-slate-300 bg-paper text-ink hover:border-navy"}`}>{money(s)}</button>
            ))}
            <span className="relative w-32">
              <input aria-label="Other monthly amount in DT" inputMode="decimal" className={`${inputCls} amount w-full pr-10`} value={monthly} onChange={(e) => setMonthly(e.target.value)} />
              <span className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 font-bold text-ink-muted">DT</span>
            </span>
          </div>
        </fieldset>
        <div className="grid gap-3 sm:grid-cols-[8rem_1fr]">
          <Field label="For how many months?"><input inputMode="numeric" className={`${inputCls} amount`} value={months} onChange={(e) => setMonths(e.target.value.replace(/\D/g, ""))} /></Field>
          <Field label="What is it for? (optional)"><input className={inputCls} maxLength={120} value={purpose} onChange={(e) => setPurpose(e.target.value)} placeholder="For example, emergency fund…" /></Field>
        </div>
        <label className="flex items-start gap-3 text-[0.9375rem]">
          <input type="checkbox" className="mt-0.5" checked={affordable} onChange={(e) => setAffordable(e.target.checked)} />
          <span>I can afford this every month without missing essentials (food, rent, bills).</span>
        </label>
        <label className="flex items-start gap-3 text-[0.9375rem]">
          <input type="checkbox" className="mt-0.5" checked={match} onChange={(e) => setMatch(e.target.checked)} />
          <span>Add the sponsor match: +5% of new savings you keep at least 7 days (up to 60 DT).</span>
        </label>
        <p className="text-sm text-ink-muted">No interest and no guaranteed return. Withdraw any time with no fee; bonuses already paid are yours to keep. Simulated money.</p>
        {check && <p role="alert" className="flex items-center gap-1.5 font-semibold text-red-700"><Icon name="alert" size={16} />{check}</p>}
        <ErrorBox error={error} />
        <Button type="submit" variant={emphasis ? "cta" : "primary"} size="lg" disabled={busy} className="self-start">{busy ? "Starting…" : "Start saving"}</Button>
      </form>
    </section>
  );
}

function Milestones({ g }: { g: Goal }) {
  return (
    <ol className="grid grid-cols-4 gap-1" aria-label="Bonus milestones">
      {g.milestones.map((ms) => (
        <li key={ms.months} className={`rounded-xl border px-2 py-2 text-center ${ms.reached ? "border-success-line bg-success-soft" : "border-line bg-ivory"}`}>
          <span className="block text-sm text-ink-muted">{ms.months} {ms.months === 1 ? "month" : "months"}</span>
          <span className="amount flex items-center justify-center gap-1 font-bold text-ink">
            {ms.reached && <Icon name="check" size={14} strokeWidth={2.5} className="text-success" />}+{money(ms.bonus_millimes)}
          </span>
          <span className="sr-only">{ms.reached ? "bonus paid" : "not reached yet"}</span>
        </li>
      ))}
    </ol>
  );
}

function GoalPanel({ g, spendable, onChange }: { g: Goal; spendable: number; onChange: () => void }) {
  const [amount, setAmount] = useState(String((g.current_period.remaining_to_target_millimes || g.monthly_target_millimes) / 1000));
  const [error, setError] = useState<string | null>(null);
  const [fieldError, setFieldError] = useState<string | null>(null);
  const [done, setDone] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const m = parseDt(amount);
  const amountRef = useRef<HTMLInputElement>(null);
  const open = g.status === "active" || g.status === "paused";
  const st = STATUS[g.status] ?? { label: g.status, tone: "gray" as const };

  async function run(fn: () => Promise<unknown>, success: string) {
    setBusy(true); setError(null); setDone(null);
    try { await fn(); setDone(success); onChange(); } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  }
  function move(kind: "deposit" | "withdraw") {
    const fail = (msg: string) => { setFieldError(msg); amountRef.current?.focus(); };
    if (!m) { fail("Enter an amount, for example 20."); return; }
    if (kind === "deposit" && m > spendable) { fail(`You can add at most ${money(spendable)} (what you can spend now).`); return; }
    if (kind === "withdraw" && m > g.balance_millimes) { fail(`You have ${money(g.balance_millimes)} saved in this goal.`); return; }
    setFieldError(null);
    run(() => postIdem(`/savings/goals/${g.id}/${kind}`, { amount_millimes: m }),
      kind === "deposit" ? `Added ${money(m)} to ${g.purpose}.` : `Moved ${money(m)} back to what you can spend.`);
  }

  return (
    <section aria-labelledby={`goal-${g.id}`} className="flex flex-col gap-4 rounded-2xl border border-line bg-paper p-4 sm:p-5">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0">
          <h2 id={`goal-${g.id}`} className="text-lg font-bold text-navy">{g.purpose}</h2>
          <p className="text-[0.9375rem] text-ink-muted"><span className="amount">{money(g.monthly_target_millimes)}</span> a month for {g.duration_months} months</p>
        </div>
        <Badge tone={st.tone} icon={st.tone === "blue" ? "save" : undefined}>{st.label}</Badge>
      </div>
      <div className="grid gap-4 sm:grid-cols-2">
        <div>
          <p className="text-[0.9375rem] text-ink-muted">Saved</p>
          <p className="amount text-[2.25rem] font-extrabold leading-none tracking-[-0.02em] text-navy">{money(g.balance_millimes)}</p>
        </div>
        <div className="text-[0.9375rem]">
          <p className="text-ink-muted">This month</p>
          <p className="font-bold text-ink">
            {g.current_period.remaining_to_target_millimes > 0
              ? <><span className="amount">{money(g.current_period.remaining_to_target_millimes)}</span> to go</>
              : <span className="inline-flex items-center gap-1 text-success"><Icon name="check" size={16} strokeWidth={2.5} />Monthly amount reached</span>}
          </p>
          <p className="text-ink-muted">Month ends {formatDate(g.current_period.ends)}</p>
        </div>
      </div>
      <Progress value={g.qualifying_months} max={g.duration_months} label="Months completed" />
      <Milestones g={g} />
      {g.sponsor_match.enabled && (
        <p className="flex flex-wrap items-center gap-1.5 text-[0.9375rem] text-ink-muted">
          <Icon name="plus" size={16} className="text-teal-ink" />Sponsor match so far <span className="amount font-bold text-ink">{money(g.sponsor_match.matched_total_millimes)}</span> of up to {money(g.sponsor_match.cap_millimes)}
        </p>
      )}

      {(open || (g.status === "completed" && g.balance_millimes > 0)) && (
        <form noValidate onSubmit={(e) => { e.preventDefault(); move(g.status === "completed" ? "withdraw" : "deposit"); }} className="flex flex-col gap-3 border-t border-line pt-4">
          <div className="flex flex-wrap items-end gap-2">
            <div className="w-36">
              <Field label="Amount (DT)" error={fieldError}>
                <input ref={amountRef} name="amount" autoComplete="off" inputMode="decimal" className={`${inputCls} amount w-full`} value={amount} aria-invalid={fieldError ? true : undefined} onChange={(e) => { setAmount(e.target.value); setFieldError(null); }} />
              </Field>
            </div>
            {open && <Button type="submit" variant="primary" disabled={busy}><Icon name="plus" size={18} />Add to savings</Button>}
            <Button variant="secondary" disabled={busy} onClick={() => move("withdraw")}>Withdraw</Button>
          </div>
          {open && (
            <div className="flex flex-wrap gap-x-4 gap-y-1">
              {g.status === "active"
                ? <Button variant="quiet" size="sm" disabled={busy} onClick={() => run(() => api(`/savings/goals/${g.id}/pause`, { method: "POST" }), "Goal paused. Paused months simply extend your plan.")}>Pause this goal</Button>
                : <Button variant="quiet" size="sm" disabled={busy} onClick={() => run(() => api(`/savings/goals/${g.id}/resume`, { method: "POST" }), "Goal resumed.")}>Resume this goal</Button>}
              {!g.sponsor_match.enabled && <Button variant="quiet" size="sm" disabled={busy} onClick={() => run(() => api(`/savings/goals/${g.id}/match`, { method: "POST" }), "Sponsor match added.")}>Add the sponsor match</Button>}
            </div>
          )}
        </form>
      )}
      {done && <p role="status" className="flex items-center gap-1.5 font-semibold text-success"><Icon name="check" size={18} />{done}</p>}
      <ErrorBox error={error} />
      <details className="group text-[0.9375rem]">
        <summary className="flex min-h-9 items-center gap-1 font-bold text-teal-ink">How this goal works<Icon name="chevronDown" size={16} className="transition-transform duration-150 group-open:rotate-180" /></summary>
        <p className="mt-1 text-ink-muted">{g.policy}</p>
        {g.periods.length > 0 && (
          <ul className="mt-2 flex flex-col divide-y divide-line">
            {g.periods.map((p) => (
              <li key={p.index} className="py-1.5">
                <span className="font-bold">Month {p.index}</span> <span className="text-ink-muted">({p.start} to {p.end})</span>: {p.qualified ? "counted" : "not counted"}
                {p.milestone ? ` · milestone ${p.milestone}` : ""}{p.match_millimes ? ` · match +${money(p.match_millimes)}` : ""}
                <span className="block text-sm text-ink-muted">{p.explanation}</span>
              </li>
            ))}
          </ul>
        )}
      </details>
    </section>
  );
}

function Save() {
  const { data, error, loading, reload } = useApi<GoalsOut>("/savings/goals");
  const [created, setCreated] = useState<string | null>(null);
  const goals = data?.goals ?? [];
  const open = goals.filter((g) => g.status === "active" || g.status === "paused");
  return (
    <div className="flex flex-col gap-5">
      <ErrorBox error={error} onRetry={reload} />
      {loading && !data && <Loading label="Loading your savings" />}
      {data && (
        <p className="text-[0.9375rem] text-ink-muted">You can spend <Amount millimes={data.spendable_millimes} className="font-bold text-ink" /> · in savings <Amount millimes={goals.reduce((a, g) => a + g.balance_millimes, 0)} className="font-bold text-ink" /></p>
      )}
      {created && <Notice tone="green">{created} is ready. Add your first amount below.</Notice>}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2 lg:items-start">
        {goals.map((g) => <GoalPanel key={g.id} g={g} spendable={data!.spendable_millimes} onChange={reload} />)}
        {data && goals.length === 0 && (
          <EmptyState icon="save" title="No savings goal yet">Pick an amount you can keep aside each month. You get bonuses at 1, 3, 6 and 12 months.</EmptyState>
        )}
        {data && open.length < 3 && <NewGoal suggested={data.suggested_monthly_millimes} emphasis={goals.length === 0} onCreated={(p) => { setCreated(p); reload(); }} />}
      </div>
      {data && open.length >= 3 && <p className="text-sm text-ink-muted">You can run up to three goals at a time.</p>}
      <Link href="/merchant/learn#saving_safely" className="inline-flex min-h-10 items-center gap-2 text-[0.9375rem] font-bold text-teal-ink"><Icon name="book" size={18} />3-minute lesson: why a small savings habit helps</Link>
    </div>
  );
}

export default function SavePage() {
  return <Shell role="merchant" active="/merchant/save" title="Save" intro="Put a little aside each month. Withdraw any time, with no fee.">{() => <Save />}</Shell>;
}
