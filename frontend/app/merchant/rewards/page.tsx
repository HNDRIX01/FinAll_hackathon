"use client";

// Rewards (D35): points, cash rewards, badges and reward history, moved out of the mission catalog.
// Points (star, "pts") are never shown as money and never change the financial assessment.

import Link from "next/link";
import { Icon } from "@/components/Icon";
import { Shell } from "@/components/Shell";
import { Amount, EmptyState, ErrorBox, Loading, Notice, Points, Section, StatusPill, buttonCls, useApi } from "@/components/ui";
import type { RewardEntry, RewardSummary } from "@/lib/api";
import { formatDate, money } from "@/lib/format";

function RewardSlab({ s }: { s: RewardSummary }) {
  return (
    <section aria-labelledby="rewards-title" className="rounded-2xl bg-navy p-5 text-ivory">
      <h2 id="rewards-title" className="text-[0.9375rem] font-semibold text-[#d9e1ee]">My rewards</h2>
      <div className="mt-2 grid gap-4 sm:grid-cols-2">
        <div>
          <p className="text-[0.9375rem] text-[#c1cbdd]">Points (not money)</p>
          <p className="amount flex items-center gap-2 text-[2.25rem] font-extrabold leading-tight text-[#cfe3ea]"><Icon name="star" size={28} strokeWidth={2} />{s.points.toLocaleString("en")} pts</p>
          <p className="text-[0.9375rem] text-[#d9e1ee]">Level {s.level}{s.next_level && <> · {s.points_to_next_level} pts to {s.next_level}</>}</p>
        </div>
        <div>
          <p className="text-[0.9375rem] text-[#c1cbdd]">Cash rewards paid</p>
          <p className="amount text-[2.25rem] font-extrabold leading-tight">{money(s.cash_issued_millimes)}</p>
          {s.cash_pending_millimes > 0 && <p className="flex items-center gap-1.5 text-[0.9375rem] text-[#f1dfa8]"><Icon name="clock" size={15} />{money(s.cash_pending_millimes)} on hold</p>}
        </div>
      </div>
      {s.badges.length > 0 && (
        <ul className="mt-4 flex flex-wrap gap-2 border-t border-white/15 pt-3" aria-label="Badges">
          {s.badges.map((b) => (
            <li key={b.code} className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-sm font-semibold ${b.earned ? "bg-ivory text-navy" : "border border-white/25 text-[#c1cbdd]"}`}>
              <Icon name={b.earned ? "check" : "lock"} size={14} strokeWidth={2.2} />{b.title}<span className="sr-only">{b.earned ? " (earned)" : " (not earned yet)"}</span>
            </li>
          ))}
        </ul>
      )}
      <p className="mt-3 text-sm text-[#c1cbdd]">{s.note}</p>
    </section>
  );
}

function Rewards() {
  const summary = useApi<RewardSummary>("/rewards/summary");
  const history = useApi<RewardEntry[]>("/rewards/history");
  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-12 lg:gap-8">
      <div className="flex min-w-0 flex-col gap-4 lg:col-span-5">
        <ErrorBox error={summary.error} onRetry={summary.reload} />
        {summary.loading && !summary.data && <Loading label="Loading your rewards" />}
        {summary.data && <RewardSlab s={summary.data} />}
        {summary.data && summary.data.reward_reversal_due_millimes > 0 && (
          <Notice tone="red">A refunded purchase means {money(summary.data.reward_reversal_due_millimes)} of rewards must be returned before new cash rewards.</Notice>
        )}
      </div>
      <div className="flex min-w-0 flex-col gap-4 lg:col-span-7">
        <Section title="Reward history">
          <ErrorBox error={history.error} onRetry={history.reload} />
          {history.loading && !history.data && <Loading label="Loading reward history" />}
          {history.data && history.data.length === 0 && (
            <EmptyState icon="gift" title="No rewards yet" action={<Link href="/merchant/missions" className={buttonCls("secondary", "sm", "no-underline")}>See missions</Link>}>
              Your first payment to a registered shop earns one.
            </EmptyState>
          )}
          {(history.data ?? []).length > 0 && (
            <ul className="divide-y divide-line rounded-2xl border border-line bg-paper">
              {(history.data ?? []).map((e) => (
                <li key={e.id} className="flex flex-wrap items-center justify-between gap-2 px-4 py-3">
                  <span className="min-w-0 flex-1">
                    <span className="block text-[0.9375rem] font-semibold text-ink">{e.title}</span>
                    {e.created_at && <span className="block text-sm text-ink-muted">{formatDate(e.created_at)}</span>}
                  </span>
                  <span className="flex items-center gap-2">
                    {e.kind === "points" ? <Points value={e.points ?? 0} /> : <Amount millimes={e.cash_millimes ?? 0} className="font-bold text-ink" />}
                    <StatusPill state={e.status} />
                  </span>
                  {e.reason && <span className="w-full text-sm text-ink-muted">{e.reason}</span>}
                </li>
              ))}
            </ul>
          )}
        </Section>
      </div>
    </div>
  );
}

export default function RewardsPage() {
  return (
    <Shell role="merchant" active="/merchant/missions" back={{ href: "/merchant/missions", label: "Missions" }}
      title="Rewards" intro="Points and cash rewards you earned. Points are not money.">
      {() => <Rewards />}
    </Shell>
  );
}
