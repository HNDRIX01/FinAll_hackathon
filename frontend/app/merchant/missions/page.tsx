"use client";

// Missions & rewards: suggestions (AI-validated or deterministic), mission cards with progress,
// clear reward and terms, badges and the reward history. Points are not money and never change
// the financial assessment.

import Link from "next/link";
import { useState } from "react";
import { Shell } from "@/components/Shell";
import { Badge, Button, Card, ErrorBox, Notice, Progress, StatusPill, useApi } from "@/components/ui";
import { api, type Mission, type MissionsOut, type Recommendation, type RewardEntry, type RewardSummary } from "@/lib/api";
import { tnd } from "@/lib/format";

function rewardText(m: Mission) {
  const parts = [];
  if (m.reward.points) parts.push(`${m.reward.points} points`);
  if (m.reward.cash_millimes) parts.push(tnd(m.reward.cash_millimes));
  if (m.code === "SAVINGS_JOURNEY") parts.push("2 + 5 + 8 + 15 DT at 1, 3, 6, 12 months");
  if (m.code === "MATCHED_SAVINGS") parts.push("5% of new savings kept, up to 60 DT");
  return parts.join(" + ") || "—";
}

function MissionCard({ m, onJoined }: { m: Mission; onJoined: () => void }) {
  const [error, setError] = useState<string | null>(null);
  const canJoin = m.joinable && !["enrolled", "in_progress", "reward_pending"].includes(m.state) && m.href !== "/merchant/save";
  async function join() {
    setError(null);
    try { await api(`/missions/${m.code}/enroll`, { method: "POST" }); onJoined(); } catch (e) { setError((e as Error).message); }
  }
  return (
    <Card title={m.title} actions={<StatusPill state={m.state} />}>
      <p className="text-sm text-slate-700">{m.description}</p>
      <p className="mt-2 text-sm"><span className="text-slate-500">Reward:</span> <b>{rewardText(m)}</b>{m.reward.cash_hold_hours ? <span className="text-xs text-slate-500"> (cash held {m.reward.cash_hold_hours} h)</span> : null}</p>
      {!m.funded && <p className="text-xs text-amber-800">Sponsor budget not available right now: no cash is promised.</p>}
      {m.current && ["enrolled", "in_progress", "reward_pending", "issued"].includes(m.current.status) && (
        <div className="mt-2">
          <Progress value={m.current.progress} max={m.current.target} label={m.current.next_step} />
          {m.current.deadline && <p className="mt-1 text-xs text-slate-500">Until {m.current.deadline.slice(0, 10)}</p>}
        </div>
      )}
      {m.current && ["reversed", "expired"].includes(m.current.status) && <p className="mt-2 text-sm text-slate-600">{m.current.next_step}</p>}
      <details className="mt-2 text-xs text-slate-600"><summary className="cursor-pointer">Terms</summary><p className="mt-1">{m.terms}</p></details>
      <div className="mt-3 flex flex-wrap gap-2">
        {canJoin && <Button onClick={join}>Join</Button>}
        {m.href === "/merchant/save" && <Link className="text-sm text-emerald-800 underline" href="/merchant/save">Go to savings →</Link>}
        {m.href === "/merchant/learn" && <Link className="text-sm text-emerald-800 underline" href="/merchant/learn">Open lessons →</Link>}
        {m.automatic && <Badge tone="blue">Starts automatically</Badge>}
        {m.sponsor_campaign && <Badge tone="gray">{m.sponsor_campaign}</Badge>}
      </div>
      <ErrorBox error={error} />
    </Card>
  );
}

function Missions() {
  const missions = useApi<MissionsOut>("/missions");
  const recs = useApi<{ source: string; recommendations: Recommendation[]; policy: string; note: string | null }>("/missions/recommendations");
  const summary = useApi<RewardSummary>("/rewards/summary");
  const history = useApi<RewardEntry[]>("/rewards/history");
  const reload = () => { missions.reload(); summary.reload(); history.reload(); recs.reload(); };

  return (
    <div className="flex flex-col gap-4">
      <div className="grid gap-4 lg:grid-cols-3">
        <Card title="My rewards" className="lg:col-span-1">
          <ErrorBox error={summary.error} />
          {summary.data && (
            <div className="flex flex-col gap-2 text-sm">
              <p><b className="text-2xl">{summary.data.points}</b> points · level <b>{summary.data.level}</b></p>
              {summary.data.next_level && <Progress value={summary.data.points - summary.data.level_floor} max={summary.data.points - summary.data.level_floor + (summary.data.points_to_next_level ?? 0)} label={`Towards ${summary.data.next_level}`} />}
              <p>Cash rewards paid: <b>{tnd(summary.data.cash_issued_millimes)}</b>{summary.data.cash_pending_millimes > 0 && <> · on hold {tnd(summary.data.cash_pending_millimes)}</>}</p>
              {summary.data.reward_reversal_due_millimes > 0 && <Notice tone="red">A refunded purchase means {tnd(summary.data.reward_reversal_due_millimes)} of rewards must be returned before new cash rewards.</Notice>}
              <div className="flex flex-wrap gap-1">{summary.data.badges.map((b) => <Badge key={b.code} tone={b.earned ? "green" : "gray"}>{b.earned ? "🏅 " : ""}{b.title}</Badge>)}</div>
              <p className="text-xs text-slate-500">{summary.data.note}</p>
            </div>
          )}
        </Card>
        <Card title="Suggested for you" className="lg:col-span-2">
          <ErrorBox error={recs.error} />
          <ul className="flex flex-col gap-2">
            {(recs.data?.recommendations ?? []).map((r) => (
              <li key={r.template_code} className="rounded border border-slate-200 p-2 text-sm">
                <p className="font-medium">{r.title}</p>
                <p className="text-slate-700">{r.reason}</p>
                {r.suggested_amount_millimes && <p className="text-xs text-slate-600">Idea: {tnd(r.suggested_amount_millimes)} a month{r.affordability_check_required ? " — only if you can afford it" : ""}</p>}
                {r.uncertainty && <p className="text-xs text-slate-500">{r.uncertainty}</p>}
              </li>
            ))}
          </ul>
          {recs.data && <p className="mt-2 text-xs text-slate-500">{recs.data.policy} ({recs.data.source.replaceAll("_", " ")})</p>}
        </Card>
      </div>
      <ErrorBox error={missions.error} />
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {(missions.data?.missions ?? []).map((m) => <MissionCard key={m.code} m={m} onJoined={reload} />)}
      </div>
      {missions.data && <p className="text-xs text-slate-500">{missions.data.note} Coming later: {missions.data.future_missions.join(", ").toLowerCase().replaceAll("_", " ")}.</p>}
      <Card title="Reward history">
        <ErrorBox error={history.error} />
        <ul className="divide-y divide-slate-100 text-sm">
          {(history.data ?? []).map((e) => (
            <li key={e.id} className="flex flex-wrap items-center justify-between gap-2 py-1.5">
              <span>{e.title}</span>
              <span className="flex items-center gap-2">
                {e.kind === "points" ? `${e.points} pts` : tnd(e.cash_millimes)} <StatusPill state={e.status} />
              </span>
              {e.reason && <span className="w-full text-xs text-slate-500">{e.reason}</span>}
            </li>
          ))}
          {history.data?.length === 0 && <li className="py-1 text-slate-500">No rewards yet.</li>}
        </ul>
      </Card>
    </div>
  );
}

export default function MissionsPage() {
  return <Shell role="merchant" active="/merchant/missions">{() => <Missions />}</Shell>;
}
