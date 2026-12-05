"use client";

// Inclusion Home: balance, Pay/Receive/Save, active missions, points and recent activity, plus the
// compact Financial progress card. The detailed analytics are not shown here (see /merchant/report).

import Link from "next/link";
import { FinancialProgressCard } from "@/components/Progress";
import { Shell } from "@/components/Shell";
import { Badge, Card, ErrorBox, Progress, StatusPill, useApi } from "@/components/ui";
import type { MissionsOut, Wallet } from "@/lib/api";
import { tnd } from "@/lib/format";

function Home() {
  const wallet = useApi<Wallet>("/wallet/me");
  const missions = useApi<MissionsOut>("/missions");
  const w = wallet.data;
  const active = (missions.data?.missions ?? []).filter((m) => ["enrolled", "in_progress", "reward_pending"].includes(m.state)).slice(0, 3);

  return (
    <div className="grid gap-4 lg:grid-cols-3">
      <div className="flex flex-col gap-4 lg:col-span-2">
        <Card title="My money" actions={<Badge tone="amber">simulated</Badge>}>
          <ErrorBox error={wallet.error} />
          {w && (
            <>
              <div className="grid gap-3 sm:grid-cols-3">
                <div>
                  <p className="text-xs uppercase tracking-wide text-slate-500">Available to spend</p>
                  <p className="text-3xl font-bold text-slate-900">{tnd(w.spendable_millimes)}</p>
                </div>
                <div>
                  <p className="text-xs uppercase tracking-wide text-slate-500">Savings</p>
                  <p className="text-2xl font-semibold text-slate-900">{tnd(w.savings_millimes)}</p>
                </div>
                <div>
                  <p className="text-xs uppercase tracking-wide text-slate-500">Total</p>
                  <p className="text-2xl font-semibold text-slate-700">{tnd(w.total_assets_millimes)}</p>
                </div>
              </div>
              {w.pending_rewards_millimes > 0 && <p className="mt-2 text-sm text-amber-800">{tnd(w.pending_rewards_millimes)} of rewards on hold (paid automatically after 24 hours).</p>}
              <div className="mt-4 flex flex-wrap gap-2">
                <Link href="/merchant/pay" className="rounded bg-emerald-800 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-700">Send money</Link>
                <Link href="/merchant/pay#receive" className="rounded border border-emerald-800 px-4 py-2 text-sm font-medium text-emerald-800 hover:bg-emerald-50">Receive</Link>
                <Link href="/merchant/save" className="rounded border border-slate-300 px-4 py-2 text-sm font-medium text-slate-800 hover:bg-slate-50">Save</Link>
              </div>
              <p className="mt-3 text-xs text-slate-500">My Inclusion ID: <span className="font-mono">{w.account.public_id}</span> · demo date {w.demo_date}</p>
            </>
          )}
        </Card>

        <Card title="My missions" actions={<Link className="text-sm text-emerald-800 underline" href="/merchant/missions">All missions</Link>}>
          <ErrorBox error={missions.error} />
          {active.length === 0 && missions.data && (
            <p className="text-sm text-slate-600">No active mission. <Link className="underline" href="/merchant/missions">Pick one</Link> that fits what you already do.</p>
          )}
          <ul className="flex flex-col gap-3">
            {active.map((m) => (
              <li key={m.code}>
                <div className="mb-1 flex items-center justify-between gap-2">
                  <span className="text-sm font-medium text-slate-900">{m.title}</span>
                  <StatusPill state={m.state} />
                </div>
                {m.current && <Progress value={m.current.progress} max={m.current.target} label={m.current.next_step} />}
              </li>
            ))}
          </ul>
          {missions.data && (
            <p className="mt-3 text-sm text-slate-700">
              <b>{missions.data.points}</b> points · level <b>{missions.data.level}</b>
              {missions.data.next_level && <span className="text-slate-500"> · {missions.data.points_to_next_level} points to {missions.data.next_level}</span>}
            </p>
          )}
          <p className="mt-1 text-xs text-slate-500">Points are not money and never change your financial assessment.</p>
        </Card>

        <Card title="Recent activity" actions={<Link className="text-sm text-emerald-800 underline" href="/merchant/pay#history">See all</Link>}>
          {w && w.recent.length === 0 && <p className="text-sm text-slate-600">No payments yet.</p>}
          <ul className="divide-y divide-slate-100">
            {(w?.recent ?? []).map((t) => (
              <li key={t.id} className="flex items-center justify-between py-2 text-sm">
                <div>
                  <p className="font-medium text-slate-900">{t.direction === "out" ? `To ${t.counterparty_name}` : `From ${t.counterparty_name}`}</p>
                  <p className="text-xs text-slate-500">{t.date} · {t.classification_label}</p>
                </div>
                <span className={t.direction === "out" ? "text-slate-900" : "text-emerald-700"}>
                  {t.direction === "out" ? "−" : "+"}{tnd(t.amount_millimes)}
                </span>
              </li>
            ))}
          </ul>
        </Card>
      </div>
      <div className="flex flex-col gap-4">
        <FinancialProgressCard compact />
        <Card title="Learn">
          <p className="text-sm text-slate-700">Three-minute lessons on budgeting, saving and paying safely.</p>
          <Link className="mt-2 inline-block text-sm font-medium text-emerald-800 underline" href="/merchant/learn">Start a lesson →</Link>
        </Card>
      </div>
    </div>
  );
}

export default function MerchantHomePage() {
  return <Shell role="merchant" active="/merchant">{() => <Home />}</Shell>;
}
