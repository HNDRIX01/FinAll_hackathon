"use client";

// Inclusion Home. Answers three questions at a glance: where am I (your wallet), what matters now (what you
// can spend, kept apart from savings and points), what can I do next (Send money, plus one next step).
// Below: recent activity, at most two missions, and the compact Financial progress card. Everything else is
// one tap away (History, Missions, My account); the detailed analytics are not shown here (D35).

import Link from "next/link";
import { Icon } from "@/components/Icon";
import { FinancialProgressCard } from "@/components/Progress";
import { Shell } from "@/components/Shell";
import { Amount, EmptyState, ErrorBox, Loading, MoreLink, Points, Progress, Section, buttonCls, useApi } from "@/components/ui";
import type { AccessRequest, Me, Mission, MissionsOut, ProgressSummary, Wallet } from "@/lib/api";
import { amountParts, displayName, formatDate, money } from "@/lib/format";

type Step = { title: string; detail: string; href: string; action: string };

/** One next step, in priority order: a partner waiting for a decision, the first payment, the mission
 *  closest to done, then the plain-language progress step. */
function nextStep(requests: AccessRequest[] | undefined, missions: Mission[] | undefined, summary: ProgressSummary | undefined): Step | null {
  const pending = (requests ?? []).filter((r) => r.status === "pending");
  if (pending.length) {
    return { title: `${displayName(pending[0].institution.name)} asked to see your report`, detail: "Nothing is shared unless you approve. Choose what they can see, or decline.", href: "/merchant/progress", action: "Review the request" };
  }
  const first = missions?.find((m) => m.code === "FIRST_PAYMENT");
  if (first && !["issued", "completed", "reward_pending"].includes(first.state)) {
    return { title: "Make your first payment", detail: `Pay a registered shop at least 5 DT and earn ${first.reward.points} pts${first.reward.cash_millimes ? ` + ${money(first.reward.cash_millimes)}` : ""}.`, href: "/merchant/pay", action: "Send money" };
  }
  const active = (missions ?? []).filter((m) => m.current && ["enrolled", "in_progress"].includes(m.current.status))
    .sort((a, b) => (b.current!.progress / b.current!.target) - (a.current!.progress / a.current!.target));
  if (active.length) {
    const m = active[0];
    return { title: m.title, detail: m.current!.next_step, href: m.href && m.href !== "/merchant/missions" ? m.href : "/merchant/pay", action: m.category === "savings" ? "Add to savings" : "Pay now" };
  }
  if (summary) return { title: summary.next_step.title, detail: summary.next_step.detail, href: summary.next_step.href, action: summary.next_step.title };
  return null;
}

function Balance({ w }: { w: Wallet }) {
  const p = amountParts(w.spendable_millimes);
  return (
    <p className="amount flex items-baseline gap-2 text-ivory">
      <span className="sr-only">{money(w.spendable_millimes)}</span>
      <span aria-hidden className="text-[3.5rem] font-extrabold leading-none tracking-[-0.04em] sm:text-[4.5rem]">{p.sign}{p.whole}</span>
      {p.millimes && <span aria-hidden className="text-2xl font-bold opacity-80">.{p.millimes}</span>}
      <span aria-hidden className="text-2xl font-bold text-[#c9d6e9]">{p.currency}</span>
    </p>
  );
}

function Wallet({ me, w, step }: { me: Me; w: Wallet; step: Step | null }) {
  return (
    <section aria-labelledby="wallet-title" className="overflow-hidden rounded-[1.375rem] shadow-[0_12px_32px_-18px_rgba(42,53,80,0.55)]">
      <div className="bg-navy px-5 pb-5 pt-4 text-ivory sm:px-7 sm:pb-6 sm:pt-5">
        <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1">
          <h2 id="wallet-title" className="text-[0.9375rem] font-semibold text-[#d9e1ee]">
            Inclusion wallet · <span className="text-ivory">{displayName(me.merchant?.display_name ?? me.display_name)}</span>
          </h2>
          <span className="amount text-sm text-[#b9c5da]">ID {w.account.public_id}</span>
        </div>
        <p className="mt-4 text-[0.9375rem] font-semibold text-[#d9e1ee]">Available to spend</p>
        <Balance w={w} />
        <dl className="mt-4 grid grid-cols-2 gap-3 border-t border-white/15 pt-3 text-[0.9375rem]">
          <div>
            <dt className="text-[#c1cbdd]">In savings</dt>
            <dd className="amount mt-0.5 text-lg font-bold">{money(w.savings_millimes)}</dd>
          </div>
          <div>
            <dt className="text-[#c1cbdd]">Reward points <span className="sr-only">(not money)</span></dt>
            <dd className="mt-0.5 inline-flex items-center gap-1 text-lg font-bold text-[#cfe3ea]"><Icon name="star" size={17} strokeWidth={2} />{w.points.toLocaleString("en")} pts</dd>
          </div>
        </dl>
        {w.pending_rewards_millimes > 0 && (
          <p className="mt-3 flex items-center gap-1.5 text-[0.9375rem] text-[#f1dfa8]"><Icon name="clock" size={16} />{money(w.pending_rewards_millimes)} of rewards on hold, paid automatically within 24 hours.</p>
        )}
        <div className="mt-5 grid grid-cols-2 gap-2 sm:flex sm:flex-wrap">
          <Link href="/merchant/pay" className={buttonCls("cta", "lg", "col-span-2 no-underline sm:min-w-52")}>
            <Icon name="send" size={20} strokeWidth={2.2} />Send money
          </Link>
          <Link href="/merchant/pay#receive" className="inline-flex min-h-12 items-center justify-center gap-2 rounded-xl border border-white/35 px-4 font-bold text-ivory no-underline transition-colors duration-150 hover:bg-white/10">
            <Icon name="receive" size={20} />Receive
          </Link>
          <Link href="/merchant/save" className="inline-flex min-h-12 items-center justify-center gap-2 rounded-xl border border-white/35 px-4 font-bold text-ivory no-underline transition-colors duration-150 hover:bg-white/10">
            <Icon name="save" size={20} />Save
          </Link>
        </div>
      </div>
      {step && (
        <div className="perforation bg-paper pt-4">
          <div className="flex flex-col gap-3 px-5 pb-5 sm:flex-row sm:items-center sm:px-7">
            <div className="min-w-0 flex-1">
              <p className="text-sm font-bold text-crimson">Your next step</p>
              <p className="text-[1.0625rem] font-bold text-ink">{step.title}</p>
              <p className="text-[0.9375rem] text-ink-muted">{step.detail}</p>
            </div>
            <Link href={step.href} className={buttonCls("primary", "md", "no-underline sm:shrink-0")}>{step.action}<Icon name="arrowRight" size={18} /></Link>
          </div>
        </div>
      )}
    </section>
  );
}

function rewardText(m: Mission) {
  const parts: string[] = [];
  if (m.reward.points) parts.push(`${m.reward.points} pts`);
  if (m.reward.cash_millimes) parts.push(money(m.reward.cash_millimes));
  return parts.join(" + ");
}

/** At most two missions: the running ones closest to done, then ones that are open to join. */
function MissionsForYou({ missions }: { missions: MissionsOut }) {
  const running = missions.missions.filter((m) => ["enrolled", "in_progress", "reward_pending"].includes(m.state))
    .sort((a, b) => ((b.current?.progress ?? 0) / (b.current?.target || 1)) - ((a.current?.progress ?? 0) / (a.current?.target || 1)));
  const open = missions.missions.filter((m) => m.funded && !["enrolled", "in_progress", "reward_pending", "issued", "completed"].includes(m.state)
    && (m.joinable || m.automatic));
  const active = [...running, ...open].slice(0, 2);
  return (
    <Section title="Missions for you" action={<MoreLink href="/merchant/missions">All missions</MoreLink>}>
      {active.length === 0 ? (
        <EmptyState icon="missions" title="No mission running" action={<Link className={buttonCls("secondary", "sm", "no-underline")} href="/merchant/missions">Choose a mission</Link>}>
          Missions reward things you already do, like paying a shop digitally.
        </EmptyState>
      ) : (
        <ul className="flex flex-col divide-y divide-line rounded-2xl border border-line bg-paper">
          {active.map((m) => (
            <li key={m.code} className="flex flex-col gap-2 p-4">
              <div className="flex flex-wrap items-baseline justify-between gap-x-3">
                <p className="font-bold text-ink">{m.title}</p>
                {rewardText(m) && <p className="text-sm text-ink-muted">You gain <span className="font-bold text-teal-ink">{rewardText(m)}</span></p>}
              </div>
              {m.current ? <Progress value={m.current.progress} max={m.current.target} label={m.current.next_step} />
                : <p className="text-[0.9375rem] text-ink">{m.description} <Link href="/merchant/missions" className="font-bold text-teal-ink">{m.automatic ? "How it works" : "Join"}</Link></p>}
              {m.state === "reward_pending" && <p className="flex items-center gap-1.5 text-sm text-amber-800"><Icon name="clock" size={15} />Reward on hold, paid within 24 hours.</p>}
            </li>
          ))}
        </ul>
      )}
      <p className="mt-2 flex flex-wrap items-center gap-x-2 text-sm text-ink-muted">
        <Points value={missions.points} /> · level {missions.level}
        {missions.next_level && <span>· {missions.points_to_next_level} pts to {missions.next_level}</span>}
      </p>
      <p className="text-sm text-ink-muted">Points are not money and never change your financial assessment.</p>
    </Section>
  );
}

function Activity({ w }: { w: Wallet }) {
  return (
    <Section title="Recent activity" action={
      <span className="flex flex-wrap items-center gap-x-3">
        <Link href="/merchant/records/new" className="inline-flex min-h-9 items-center gap-1 text-[0.9375rem] font-bold text-teal-ink hover:underline"><Icon name="plus" size={16} strokeWidth={2} />Add activity</Link>
        {w.recent.length > 0 && <MoreLink href="/merchant/records">See all</MoreLink>}
      </span>}>
      {w.recent.length === 0 ? (
        <EmptyState icon="send" title="No payments yet" action={<Link className={buttonCls("secondary", "sm", "no-underline")} href="/merchant/pay">Send your first payment</Link>}>
          Payments you send and receive appear here with their receipts.
        </EmptyState>
      ) : (
        <ul className="divide-y divide-line rounded-2xl border border-line bg-paper">
          {w.recent.map((t) => (
            <li key={t.id} className="flex items-center gap-3 px-4 py-3">
              <span className={`grid h-9 w-9 shrink-0 place-items-center rounded-full ${t.direction === "out" ? "bg-slate-100 text-navy" : "bg-success-soft text-success"}`}>
                <Icon name={t.direction === "out" ? "send" : "receive"} size={18} />
              </span>
              <div className="min-w-0 flex-1">
                <p className="truncate font-semibold text-ink">{t.direction === "out" ? "To " : "From "}{displayName(t.counterparty_name)}</p>
                <p className="text-sm text-ink-muted">{formatDate(t.date)} · {t.classification_label}</p>
              </div>
              <Amount millimes={t.amount_millimes} signed={t.direction === "out" ? "out" : "in"}
                className={`text-right font-bold ${t.direction === "out" ? "text-ink" : "text-success"}`} />
            </li>
          ))}
        </ul>
      )}
    </Section>
  );
}

type LearnToday = { enrolled: boolean; state: string; completed_days: number; total_days: number };

/** One optional learning tile (Phase 3): today's lesson and progress, never a dashboard. */
function LearningTile() {
  const { data } = useApi<LearnToday>("/learn/today");
  if (!data) return null;
  const line = !data.enrolled ? "Start the 30-day money challenge: one short question a day."
    : data.state === "ready" ? `Today's question is ready · ${data.completed_days}/${data.total_days} days done`
      : data.state === "finished" ? `Challenge finished · ${data.total_days}/${data.total_days} days`
        : `Done for today · ${data.completed_days}/${data.total_days} days`;
  return (
    <Link href="/merchant/learn" className="group flex items-center gap-3 rounded-2xl border border-line bg-paper p-4 no-underline hover:border-slate-300">
      <span className="grid h-10 w-10 shrink-0 place-items-center rounded-full bg-emerald-50 text-teal-ink"><Icon name={data.state === "done_today" || data.state === "finished" ? "check" : "book"} size={20} /></span>
      <span className="min-w-0 flex-1">
        <span className="block font-bold text-ink">Daily lesson</span>
        <span className="block text-[0.9375rem] text-ink-muted">{line}</span>
      </span>
      <Icon name="chevronRight" size={20} className="text-ink-muted group-hover:text-ink" />
    </Link>
  );
}

function Home({ me }: { me: Me }) {
  const wallet = useApi<Wallet>("/wallet/me");
  const missions = useApi<MissionsOut>("/missions");
  const summary = useApi<ProgressSummary>("/progress/summary");
  const requests = useApi<AccessRequest[]>("/consent/requests");
  const w = wallet.data;
  const step = nextStep(requests.data, missions.data?.missions, summary.data);
  const first = displayName(me.merchant?.display_name ?? me.display_name);

  return (
    <div className="flex flex-col gap-6">
      <h1 className="text-[1.375rem] font-extrabold leading-tight tracking-[-0.01em] text-navy sm:text-[1.625rem]">Hello, {first}</h1>
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12 lg:gap-8">
        <div className="flex min-w-0 flex-col gap-6 lg:col-span-7">
          <ErrorBox error={wallet.error} onRetry={wallet.reload} />
          {w ? <Wallet me={me} w={w} step={step} /> : !wallet.error && <div className="h-72 animate-pulse rounded-[1.375rem] bg-slate-200" aria-hidden />}
          {w && <Activity w={w} />}
        </div>
        <div className="flex min-w-0 flex-col gap-6 lg:col-span-5">
          <ErrorBox error={missions.error} onRetry={missions.reload} />
          {missions.data ? <MissionsForYou missions={missions.data} /> : !missions.error && <Loading label="Loading missions" />}
          <LearningTile />
          <FinancialProgressCard compact />
        </div>
      </div>
    </div>
  );
}

export default function MerchantHomePage() {
  return <Shell role="merchant" active="/merchant">{(me) => <Home me={me} />}</Shell>;
}
