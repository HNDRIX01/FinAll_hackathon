"use client";

import { useEffect, useState, type ReactNode } from "react";
import { api } from "@/lib/api";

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

export function Card({ title, children, actions, className = "" }: { title?: ReactNode; children: ReactNode; actions?: ReactNode; className?: string }) {
  return (
    <section className={`rounded-lg border border-slate-200 bg-white p-4 shadow-sm ${className}`}>
      {(title || actions) && (
        <div className="mb-3 flex items-start justify-between gap-2">
          {title && <h2 className="text-base font-semibold text-slate-900">{title}</h2>}
          {actions}
        </div>
      )}
      {children}
    </section>
  );
}

const TONES = {
  gray: "bg-slate-100 text-slate-700 border-slate-200",
  blue: "bg-blue-50 text-blue-800 border-blue-200",
  green: "bg-emerald-50 text-emerald-800 border-emerald-200",
  amber: "bg-amber-50 text-amber-900 border-amber-300",
  red: "bg-red-50 text-red-800 border-red-200",
  violet: "bg-violet-50 text-violet-800 border-violet-200",
} as const;
export type Tone = keyof typeof TONES;

export function Badge({ children, tone = "gray", title }: { children: ReactNode; tone?: Tone; title?: string }) {
  return (
    <span title={title} className={`inline-flex items-center gap-1 rounded border px-1.5 py-0.5 text-xs font-medium ${TONES[tone]}`}>
      {children}
    </span>
  );
}

export function StateBadge({ state }: { state: string }) {
  const tone: Tone = state === "accepted" ? "green" : state === "quarantined" || state === "rejected" ? "red" : "amber";
  const icon = state === "accepted" ? "✓" : state === "quarantined" ? "⚠" : state === "rejected" ? "✕" : "…";
  return <Badge tone={tone}>{icon} {state.replace("_", " ")}</Badge>;
}

export function ConfidenceBadge({ value, verified }: { value: number | null; verified?: boolean }) {
  if (value === null || value === undefined) return <Badge tone="amber" title="Excluded or pending: no source confidence">— excluded</Badge>;
  const tone: Tone = value >= 90 ? "green" : value >= 70 ? "blue" : value >= 45 ? "amber" : "gray";
  return (
    <span className="inline-flex items-center gap-1">
      <Badge tone={tone} title="Source confidence (policy v1, heuristic): not accuracy or repayment probability">
        source {value}%
      </Badge>
      {verified !== undefined && (
        <Badge tone={verified ? "violet" : "gray"} title="Independently verified (simulated sources are labeled)">
          {verified ? "verified (sim.)" : "not verified"}
        </Badge>
      )}
    </span>
  );
}

export function SeverityBadge({ severity }: { severity: string }) {
  const tone: Tone = severity === "high" || severity === "blocking" ? "red" : severity === "medium" ? "amber" : "gray";
  const icon = tone === "red" ? "⛔" : tone === "amber" ? "⚠" : "ℹ";
  return <Badge tone={tone}>{icon} {severity}</Badge>;
}

export function ErrorBox({ error }: { error?: string | null }) {
  if (!error) return null;
  return <div role="alert" className="rounded border border-red-200 bg-red-50 p-2 text-sm text-red-800">{error}</div>;
}

export function Notice({ children, tone = "blue" }: { children: ReactNode; tone?: Tone }) {
  return <div className={`rounded border p-2 text-sm ${TONES[tone]}`}>{children}</div>;
}

export function Button({ children, onClick, disabled, variant = "primary", type = "button" }: {
  children: ReactNode; onClick?: () => void; disabled?: boolean; variant?: "primary" | "secondary" | "danger"; type?: "button" | "submit";
}) {
  const styles = {
    primary: "bg-slate-900 text-white hover:bg-slate-700",
    secondary: "border border-slate-300 bg-white text-slate-800 hover:bg-slate-50",
    danger: "bg-red-700 text-white hover:bg-red-600",
  }[variant];
  return (
    <button type={type} onClick={onClick} disabled={disabled}
      className={`rounded px-3 py-1.5 text-sm font-medium disabled:cursor-not-allowed disabled:opacity-50 ${styles}`}>
      {children}
    </button>
  );
}

export function Field({ label, children, hint }: { label: string; children: ReactNode; hint?: string }) {
  return (
    <label className="flex flex-col gap-1 text-sm">
      <span className="font-medium text-slate-700">{label}</span>
      {children}
      {hint && <span className="text-xs text-slate-500">{hint}</span>}
    </label>
  );
}

export const inputCls = "rounded border border-slate-300 px-2 py-1 text-sm focus:border-slate-500 focus:outline-none";

export function Stat({ label, value, sub }: { label: string; value: ReactNode; sub?: ReactNode }) {
  return (
    <div className="rounded border border-slate-200 bg-slate-50 p-3">
      <div className="text-xs uppercase tracking-wide text-slate-500">{label}</div>
      <div className="mt-1 text-lg font-semibold text-slate-900">{value}</div>
      {sub && <div className="mt-0.5 text-xs text-slate-600">{sub}</div>}
    </div>
  );
}

/** Accessible progress bar (missions, savings). Shows the numbers as text too. */
export function Progress({ value, max, label, tone = "emerald" }: { value: number; max: number; label: string; tone?: "emerald" | "blue" | "amber" }) {
  const pctDone = max > 0 ? Math.min(100, Math.round((value / max) * 100)) : 0;
  const bar = { emerald: "bg-emerald-600", blue: "bg-blue-600", amber: "bg-amber-500" }[tone];
  return (
    <div>
      <div className="mb-1 flex justify-between text-xs text-slate-600"><span>{label}</span><span>{value} / {max}</span></div>
      <div role="progressbar" aria-label={label} aria-valuemin={0} aria-valuemax={max} aria-valuenow={value}
        className="h-2.5 w-full overflow-hidden rounded-full bg-slate-200">
        <div className={`h-full ${bar}`} style={{ width: `${pctDone}%` }} />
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
  return <Badge tone={s.tone}>{s.label}</Badge>;
}
