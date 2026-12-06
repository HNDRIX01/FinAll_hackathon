"use client";

// Inclusion UI kit. Every export keeps its earlier name and props so all pages keep working; the look comes
// from the brand tokens in globals.css (navy ink, slate-teal secondary, ivory canvas, crimson primary action).

import Link from "next/link";
import { useEffect, useState, type ReactNode } from "react";
import { api } from "@/lib/api";
import { money, tnd } from "@/lib/format";
import { Icon, type IconName } from "./Icon";

export function useApi<T>(path: string | null) {
  const [state, setState] = useState<{ data?: T; error?: string; loading: boolean }>({ loading: true });
  const [tick, setTick] = useState(0);
  useEffect(() => {
    if (!path) return;
    let cancelled = false;
    api<T>(path)
      .then((data) => !cancelled && setState({ data, loading: false }))
      .catch((e: Error) => !cancelled && setState({ error: e.message, loading: false }));
    return () => {
      cancelled = true;
    };
  }, [path, tick]);
  return { ...state, reload: () => setTick((t) => t + 1) };
}

/* ------------------------------------------------------------------ structure */

export function PageHeader({ title, intro, actions }: { title: ReactNode; intro?: ReactNode; actions?: ReactNode }) {
  return (
    <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
      <div className="min-w-0 max-w-2xl">
        <h1 className="text-[1.75rem] font-extrabold leading-tight tracking-[-0.02em] text-navy sm:text-[2rem]">{title}</h1>
        {intro && <p className="mt-1 text-base text-ink-muted">{intro}</p>}
      </div>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </div>
  );
}

/** An unboxed region on the canvas: heading plus optional link, used for lists and groups. */
export function Section({ title, action, children, className = "", id }: { title: ReactNode; action?: ReactNode; children: ReactNode; className?: string; id?: string }) {
  return (
    <section className={className} id={id} aria-labelledby={id ? `${id}-title` : undefined}>
      <div className="mb-2 flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1">
        <h2 id={id ? `${id}-title` : undefined} className="text-lg font-bold text-navy">{title}</h2>
        {action}
      </div>
      {children}
    </section>
  );
}

export function Card({ title, children, actions, className = "" }: { title?: ReactNode; children: ReactNode; actions?: ReactNode; className?: string }) {
  return (
    <section className={`rounded-2xl border border-line bg-paper p-4 sm:p-5 ${className}`}>
      {(title || actions) && (
        <div className="mb-3 flex flex-wrap items-start justify-between gap-2">
          {title && <h2 className="text-lg font-bold leading-snug text-navy">{title}</h2>}
          {actions}
        </div>
      )}
      {children}
    </section>
  );
}

/* ------------------------------------------------------------------ badges and states */

const TONES = {
  gray: "bg-slate-100 text-slate-700 border-slate-200",
  blue: "bg-blue-50 text-blue-800 border-blue-200",
  teal: "bg-emerald-50 text-emerald-800 border-emerald-200",
  green: "bg-success-soft text-success border-success-line",
  amber: "bg-amber-50 text-amber-900 border-amber-200",
  red: "bg-red-50 text-red-800 border-red-200",
  violet: "bg-violet-50 text-violet-800 border-violet-200",
} as const;
export type Tone = keyof typeof TONES;

const TONE_ICON: Partial<Record<Tone, IconName>> = { green: "check", amber: "clock", red: "alert" };

export function Badge({ children, tone = "gray", title, icon }: { children: ReactNode; tone?: Tone; title?: string; icon?: IconName | null }) {
  const ic = icon === null ? null : icon ?? TONE_ICON[tone];
  return (
    <span title={title} className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[0.8125rem] font-semibold leading-5 ${TONES[tone]}`}>
      {ic && <Icon name={ic} size={14} strokeWidth={2} />}
      {children}
    </span>
  );
}

export function StateBadge({ state }: { state: string }) {
  const tone: Tone = state === "accepted" ? "green" : state === "quarantined" || state === "rejected" ? "red" : "amber";
  const icon: IconName = state === "accepted" ? "check" : state === "rejected" ? "x" : state === "quarantined" ? "alert" : "clock";
  return <Badge tone={tone} icon={icon}>{state.replace("_", " ")}</Badge>;
}

export function ConfidenceBadge({ value, verified }: { value: number | null; verified?: boolean }) {
  if (value === null || value === undefined) return <Badge tone="amber" icon="alert" title="Excluded or pending: no source confidence">excluded</Badge>;
  const tone: Tone = value >= 90 ? "green" : value >= 70 ? "blue" : value >= 45 ? "amber" : "gray";
  return (
    <span className="inline-flex flex-wrap items-center gap-1">
      <Badge tone={tone} icon={null} title="Source confidence (policy v1, heuristic): not accuracy or repayment probability">
        source {value}%
      </Badge>
      {verified !== undefined && (
        <Badge tone={verified ? "violet" : "gray"} icon={verified ? "shield" : null} title="Independently verified (simulated sources are labeled)">
          {verified ? "verified (sim.)" : "not verified"}
        </Badge>
      )}
    </span>
  );
}

export function SeverityBadge({ severity }: { severity: string }) {
  const tone: Tone = severity === "high" || severity === "blocking" ? "red" : severity === "medium" ? "amber" : "gray";
  return <Badge tone={tone} icon={tone === "red" ? "alert" : tone === "amber" ? "alert" : "info"}>{severity}</Badge>;
}

/** Error with the problem in words and, when possible, a recovery action. */
export function ErrorBox({ error, onRetry }: { error?: string | null; onRetry?: () => void }) {
  if (!error) return null;
  return (
    <div role="alert" className="flex items-start gap-2 rounded-xl border border-red-200 bg-red-50 p-3 text-[0.9375rem] text-red-800">
      <Icon name="alert" size={18} className="mt-0.5" />
      <div className="min-w-0 flex-1">
        <p><span className="font-bold">Problem: </span>{error}</p>
        {onRetry && <button type="button" onClick={onRetry} className="mt-1 font-semibold underline">Try again</button>}
      </div>
    </div>
  );
}

const NOTICE_ICON: Record<Tone, IconName> = { gray: "info", blue: "info", teal: "info", green: "check", amber: "alert", red: "alert", violet: "shield" };

export function Notice({ children, tone = "blue", icon }: { children: ReactNode; tone?: Tone; icon?: IconName }) {
  return (
    <div className={`flex items-start gap-2 rounded-xl border p-3 text-[0.9375rem] ${TONES[tone]}`}>
      <Icon name={icon ?? NOTICE_ICON[tone]} size={18} className="mt-0.5" />
      <div className="min-w-0 flex-1">{children}</div>
    </div>
  );
}

/* ------------------------------------------------------------------ controls */

type Variant = "primary" | "cta" | "secondary" | "quiet" | "danger";
const BUTTON = {
  primary: "bg-navy text-ivory hover:bg-[#2c3c5c]",
  cta: "bg-crimson text-white hover:bg-crimson-hover",
  secondary: "border border-slate-teal bg-paper text-teal-ink hover:bg-emerald-50",
  quiet: "text-teal-ink underline-offset-4 hover:underline",
  danger: "border border-red-600 bg-paper text-red-700 hover:bg-red-50",
} as const;
const SIZE = { md: "min-h-11 px-4 text-base", sm: "min-h-9 px-3 text-[0.9375rem]", lg: "min-h-12 px-5 text-[1.0625rem]" } as const;

export function buttonCls(variant: Variant = "primary", size: keyof typeof SIZE = "md", extra = "") {
  return `inline-flex max-w-full items-center justify-center gap-2 rounded-xl text-center font-bold leading-tight transition-colors duration-150 disabled:cursor-not-allowed disabled:opacity-45 ${SIZE[size]} ${BUTTON[variant]} ${extra}`;
}

export function Button({ children, onClick, disabled, variant = "primary", type = "button", size = "md", className = "", id, ariaDescribedBy }: {
  children: ReactNode; onClick?: () => void; disabled?: boolean; variant?: Variant; type?: "button" | "submit";
  size?: keyof typeof SIZE; className?: string; id?: string; ariaDescribedBy?: string;
}) {
  return (
    <button id={id} type={type} onClick={onClick} disabled={disabled} aria-describedby={ariaDescribedBy}
      className={buttonCls(variant, size, className)}>
      {children}
    </button>
  );
}

export function ButtonLink({ href, children, variant = "secondary", size = "md", className = "" }: {
  href: string; children: ReactNode; variant?: Variant; size?: keyof typeof SIZE; className?: string;
}) {
  return <Link href={href} className={buttonCls(variant, size, `no-underline ${className}`)}>{children}</Link>;
}

/** A text link with a chevron, for "See all" style navigation. */
export function MoreLink({ href, children }: { href: string; children: ReactNode }) {
  return (
    <Link href={href} className="inline-flex min-h-9 items-center gap-1 text-[0.9375rem] font-bold text-teal-ink hover:underline">
      {children}<Icon name="chevronRight" size={16} strokeWidth={2} />
    </Link>
  );
}

export function Field({ label, children, hint, error }: { label: string; children: ReactNode; hint?: string; error?: string | null }) {
  return (
    <label className="flex min-w-0 flex-col gap-1.5">
      <span className="text-[0.9375rem] font-bold text-ink">{label}</span>
      {children}
      {hint && !error && <span className="text-sm text-ink-muted">{hint}</span>}
      {error && <span className="flex items-center gap-1 text-sm font-semibold text-red-700"><Icon name="alert" size={15} />{error}</span>}
    </label>
  );
}

export const inputCls =
  "min-h-11 min-w-0 rounded-xl border border-slate-300 bg-paper px-3 text-base text-ink transition-colors duration-150 hover:border-slate-400 focus:border-navy focus:outline-2 focus:outline-offset-2 focus:outline-navy aria-[invalid=true]:border-red-600";

/* ------------------------------------------------------------------ data display */

export function Stat({ label, value, sub }: { label: string; value: ReactNode; sub?: ReactNode }) {
  return (
    <div className="rounded-xl border border-line bg-paper p-3">
      <div className="text-sm font-semibold text-ink-muted">{label}</div>
      <div className="amount mt-0.5 text-lg font-bold text-ink">{value}</div>
      {sub && <div className="mt-0.5 text-sm text-ink-muted">{sub}</div>}
    </div>
  );
}

/** Money with tabular numerals. `signed` shows +/− for direction. */
export function Amount({ millimes, signed, full, className = "" }: { millimes: number; signed?: "in" | "out"; full?: boolean; className?: string }) {
  const text = full ? tnd(millimes) : money(millimes);
  const prefix = signed === "in" ? "+" : signed === "out" ? "−" : "";
  return <span className={`amount whitespace-nowrap ${className}`} data-amount>{prefix}{text}</span>;
}

/** Reward points: always a star and "pts", never a currency, so they cannot be mistaken for money. */
export function Points({ value, className = "" }: { value: number; className?: string }) {
  return (
    <span className={`amount inline-flex items-center gap-1 whitespace-nowrap font-bold text-teal-ink ${className}`}>
      <Icon name="star" size={16} strokeWidth={2} />{value.toLocaleString("en")} pts
    </span>
  );
}

/** Accessible progress bar (missions, savings). Shows the numbers as text too. */
export function Progress({ value, max, label, tone = "emerald" }: { value: number; max: number; label: string; tone?: "emerald" | "blue" | "amber" }) {
  const pctDone = max > 0 ? Math.min(100, Math.round((value / max) * 100)) : 0;
  const bar = { emerald: "bg-slate-teal", blue: "bg-navy", amber: "bg-amber-500" }[tone];
  return (
    <div>
      <div className="mb-1 flex justify-between gap-3 text-sm text-ink-muted"><span className="min-w-0">{label}</span><span className="amount shrink-0 font-semibold text-ink">{value} of {max}</span></div>
      <div role="progressbar" aria-label={label} aria-valuemin={0} aria-valuemax={max} aria-valuenow={value}
        className="h-2 w-full overflow-hidden rounded-full bg-slate-200">
        <div className={`h-full rounded-full ${bar}`} style={{ width: `${pctDone}%` }} />
      </div>
    </div>
  );
}

export function Skeleton({ lines = 3, className = "" }: { lines?: number; className?: string }) {
  return (
    <div className={`flex flex-col gap-2 ${className}`} aria-hidden>
      {Array.from({ length: lines }, (_, i) => <div key={i} className="h-4 animate-pulse rounded bg-slate-200" style={{ width: `${90 - i * 18}%` }} />)}
    </div>
  );
}

export function Loading({ label = "Loading" }: { label?: string }) {
  return <div role="status" aria-live="polite"><span className="sr-only">{label}…</span><Skeleton /></div>;
}

export function EmptyState({ icon = "info", title, children, action }: { icon?: IconName; title: string; children?: ReactNode; action?: ReactNode }) {
  return (
    <div className="flex items-start gap-3 rounded-xl border border-dashed border-slate-300 p-4">
      <span className="mt-0.5 rounded-full bg-emerald-50 p-2 text-teal-ink"><Icon name={icon} size={18} /></span>
      <div className="min-w-0">
        <p className="font-bold text-ink">{title}</p>
        {children && <div className="text-[0.9375rem] text-ink-muted">{children}</div>}
        {action && <div className="mt-2">{action}</div>}
      </div>
    </div>
  );
}

/** Plain-language status for missions and rewards. */
export const MISSION_STATE: Record<string, { label: string; tone: Tone }> = {
  available: { label: "Available", tone: "gray" },
  enrolled: { label: "Joined", tone: "blue" },
  in_progress: { label: "In progress", tone: "blue" },
  completed: { label: "Completed", tone: "green" },
  reward_pending: { label: "Reward pending", tone: "amber" },
  issued: { label: "Reward paid", tone: "green" },
  reversed: { label: "Reward taken back", tone: "red" },
  expired: { label: "Period ended", tone: "gray" },
  paused: { label: "Paused", tone: "gray" },
  pending: { label: "On hold", tone: "amber" },
  unfunded: { label: "Not funded", tone: "gray" },
  blocked: { label: "Paused", tone: "red" },
  reversal_due: { label: "To be returned", tone: "red" },
};

export function StatusPill({ state }: { state: string }) {
  const s = MISSION_STATE[state] ?? { label: state.replaceAll("_", " "), tone: "gray" as Tone };
  return <Badge tone={s.tone} icon={s.tone === "blue" ? null : undefined}>{s.label}</Badge>;
}
