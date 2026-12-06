"use client";

// Missions: the full catalog. Each mission says what to do, why it helps, the progress so far and what you
// gain. Points (star, "pts") stay visibly apart from cash rewards (DT) and never change the financial
// assessment. Rewards, badges and reward history live on /merchant/rewards (D35).

import Link from "next/link";
import { useState } from "react";
import { Icon } from "@/components/Icon";
import { Shell } from "@/components/Shell";
import { Amount, Button, ErrorBox, Loading, Points, Progress, Section, StatusPill, buttonCls, useApi } from "@/components/ui";
import { api, type Mission, type MissionsOut, type Recommendation, type RewardSummary } from "@/lib/api";
import { money } from "@/lib/format";

function Gain({ m }: { m: Mission }) {
  if (m.code === "SAVINGS_JOURNEY") return <span>Bonuses of 2, 5, 8 and 15 DT at 1, 3, 6 and 12 months</span>;
  if (m.code === "MATCHED_SAVINGS") return <span>5% of new savings you keep, up to 60 DT</span>;
  return (
    <span className="inline-flex flex-wrap items-center gap-x-2">
      {m.reward.points > 0 && <Points value={m.reward.points} />}
      {m.reward.points > 0 && m.reward.cash_millimes > 0 && <span aria-hidden>+</span>}
      {m.reward.cash_millimes > 0 && <Amount millimes={m.reward.cash_millimes} className="font-bold text-ink" />}
      {m.reward.cash_hold_hours > 0 && <span className="text-sm text-ink-muted">(cash paid after {m.reward.cash_hold_hours} hours)</span>}
    </span>
  );
}

/** Why each mission is good for you, in one sentence. Missions reward habits, never extra spending. */
const WHY: Record<string, string> = {
  FIRST_PAYMENT: "Paying digitally leaves a record, so your history grows without extra paperwork.",
  GROCERY_HABIT: "Paying for things you already buy builds a steady, recorded routine.",
  CASHLESS_START: "Digital payments are safer than carrying cash and are recorded for you.",
  FIRST_MERCHANT_RECEIPT: "Sales paid in the app count as confirmed income in your history.",
  SAVINGS_JOURNEY: "A small amount every month builds a cushion for slow months.",
  MATCHED_SAVINGS: "Money you keep saved grows a little faster.",
  FINANCIAL_LITERACY: "Three minutes of practical tips you can use the same day.",
};

function MissionRow({ m, onJoined }: { m: Mission; onJoined: () => void }) {
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const running = ["enrolled", "in_progress", "reward_pending"].includes(m.state);
  const canJoin = m.joinable && !running && m.href !== "/merchant/save";
  async function join() {
    setError(null); setBusy(true);
    try { await api(`/missions/${m.code}/enroll`, { method: "POST" }); onJoined(); } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  }
  return (
    <li className="flex flex-col gap-2.5 p-4 sm:p-5">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <h3 className="text-[1.0625rem] font-bold text-ink">{m.title}</h3>
        <StatusPill state={m.state} />
      </div>
      <dl className="grid gap-1 text-[0.9375rem] sm:grid-cols-[7rem_1fr]">
        <dt className="text-ink-muted">What to do</dt><dd className="text-ink">{m.description}</dd>
        {WHY[m.code] && <><dt className="text-ink-muted">Why it helps</dt><dd className="text-ink">{WHY[m.code]}</dd></>}
        <dt className="text-ink-muted">You gain</dt><dd><Gain m={m} /></dd>
      </dl>
      {!m.funded && <p className="flex items-center gap-1.5 text-sm text-amber-800"><Icon name="info" size={15} />The sponsor budget is used up for now, so no cash is promised.</p>}
      {m.current && ["enrolled", "in_progress", "reward_pending", "issued"].includes(m.current.status) && (
        <div>
          <Progress value={m.current.progress} max={m.current.target} label={m.current.next_step} />
          {m.current.deadline && <p className="mt-1 text-sm text-ink-muted">Until {m.current.deadline.slice(0, 10)}</p>}
        </div>
      )}
      {m.current && ["reversed", "expired"].includes(m.current.status) && <p className="text-[0.9375rem] text-ink-muted">{m.current.next_step}</p>}
      <div className="flex flex-wrap items-center gap-3">
        {canJoin && <Button variant="primary" size="sm" disabled={busy} onClick={join}>{busy ? "Joining…" : "Join this mission"}</Button>}
        {m.href === "/merchant/save" && <Link className={buttonCls("secondary", "sm", "no-underline")} href="/merchant/save">Go to Save</Link>}
        {m.href === "/merchant/learn" && <Link className={buttonCls("secondary", "sm", "no-underline")} href="/merchant/learn">Open lessons</Link>}
        {running && m.href === "/merchant/pay" && <Link className={buttonCls("secondary", "sm", "no-underline")} href="/merchant/pay">Pay now</Link>}
        {m.automatic && <span className="text-sm text-ink-muted">Starts automatically</span>}
        <details className="group w-full text-sm text-ink-muted">
          <summary className="inline-flex min-h-8 items-center gap-1 font-bold text-teal-ink">Full terms<Icon name="chevronDown" size={15} className="transition-transform duration-150 group-open:rotate-180" /></summary>
          <p className="mt-1">{m.terms}</p>
        </details>
      </div>
      <ErrorBox error={error} />
    </li>
  );
}

function Missions() {
  const missions = useApi<MissionsOut>("/missions");
  const recs = useApi<{ source: string; recommendations: Recommendation[]; policy: string; note: string | null }>("/missions/recommendations");
  const summary = useApi<RewardSummary>("/rewards/summary");
  const reload = () => { missions.reload(); summary.reload(); recs.reload(); };
  const all = missions.data?.missions ?? [];
  const groups = [
    { id: "running", title: "In progress", items: all.filter((m) => ["enrolled", "in_progress", "reward_pending"].includes(m.state)) },
    { id: "open", title: "Ready to join", items: all.filter((m) => !["enrolled", "in_progress", "reward_pending", "issued", "completed"].includes(m.state)) },
    { id: "done", title: "Done", items: all.filter((m) => ["issued", "completed"].includes(m.state)) },
  ].filter((g) => g.items.length);

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-12 lg:gap-8">
      <div className="flex min-w-0 flex-col gap-6 lg:col-span-7">
        <ErrorBox error={missions.error} onRetry={missions.reload} />
        {missions.loading && !missions.data && <Loading label="Loading missions" />}
        {groups.map((g) => (
          <Section key={g.id} id={`missions-${g.id}`} title={g.title}>
            <ul className="divide-y divide-line rounded-2xl border border-line bg-paper">
              {g.items.map((m) => <MissionRow key={m.code} m={m} onJoined={reload} />)}
            </ul>
          </Section>
        ))}
        {missions.data && missions.data.future_missions.length > 0 && (
          <p className="text-sm text-ink-muted">Coming later: {missions.data.future_missions.join(", ").toLowerCase().replaceAll("_", " ")}.</p>
        )}
      </div>
      <div className="flex min-w-0 flex-col gap-6 lg:col-span-5">
        <ErrorBox error={summary.error} onRetry={summary.reload} />
        {summary.data && (
          <Link href="/merchant/rewards" className="group flex items-center gap-4 rounded-2xl bg-navy p-5 text-ivory no-underline">
            <span className="min-w-0 flex-1">
              <span className="block text-[0.9375rem] font-semibold text-[#d9e1ee]">My rewards</span>
              <span className="mt-1 flex flex-wrap items-baseline gap-x-4 gap-y-1">
                <span className="amount inline-flex items-center gap-1.5 text-2xl font-extrabold text-[#cfe3ea]"><Icon name="star" size={22} strokeWidth={2} />{summary.data.points.toLocaleString("en")} pts</span>
                <span className="text-[0.9375rem] text-[#d9e1ee]">{money(summary.data.cash_issued_millimes)} cash paid</span>
              </span>
              <span className="mt-1 block text-[0.9375rem] text-[#d9e1ee]">Badges and reward history</span>
            </span>
            <Icon name="chevronRight" size={22} className="text-[#d9e1ee] group-hover:text-ivory" />
          </Link>
        )}
        <Section title="Suggested for you">
          <ErrorBox error={recs.error} onRetry={recs.reload} />
          <ul className="flex flex-col gap-2">
            {(recs.data?.recommendations ?? []).map((r) => (
              <li key={r.template_code} className="rounded-2xl border border-emerald-200 bg-emerald-50/70 p-4">
                <p className="font-bold text-ink">{r.title}</p>
                <p className="text-[0.9375rem] text-ink">{r.reason}</p>
                {r.suggested_amount_millimes && <p className="mt-1 text-[0.9375rem] text-ink-muted">Idea: <span className="amount font-bold text-ink">{money(r.suggested_amount_millimes)}</span> a month{r.affordability_check_required ? ", only if you can afford it" : ""}</p>}
                {r.uncertainty && <p className="text-sm text-ink-muted">{r.uncertainty}</p>}
              </li>
            ))}
          </ul>
          {recs.data && <p className="mt-2 text-sm text-ink-muted">{recs.data.policy}</p>}
        </Section>
        <Link href="/merchant/learn" className="group flex items-center gap-3 rounded-2xl border border-line bg-paper p-4 no-underline hover:border-slate-300">
          <span className="grid h-10 w-10 shrink-0 place-items-center rounded-full bg-emerald-50 text-teal-ink"><Icon name="book" size={20} /></span>
          <span className="min-w-0 flex-1"><span className="block font-bold text-ink">Lessons</span><span className="block text-[0.9375rem] text-ink-muted">Pass a 3-minute quiz to earn points.</span></span>
          <Icon name="chevronRight" size={20} className="text-ink-muted" />
        </Link>
      </div>
    </div>
  );
}

export default function MissionsPage() {
  return <Shell role="merchant" active="/merchant/missions" title="Missions" intro="Earn points for good habits you already have. Missions never ask you to spend more.">{() => <Missions />}</Shell>;
}
