"use client";

// The user's own records, progress and detailed report: secondary pages, always available to the owner
// (D35). Each list shows only the entries a page needs, so no page repeats the whole catalogue.

import Link from "next/link";
import { Icon, type IconName } from "./Icon";

export type RecordLink = "history" | "progress" | "rewards" | "reviews" | "sources" | "report" | "passport" | "detailed";

const LINKS: Record<RecordLink, { href: string; label: string; detail: string; icon: IconName }> = {
  history: { href: "/merchant/records", label: "History", detail: "Money in and out, bills and savings", icon: "history" },
  progress: { href: "/merchant/progress", label: "Financial progress", detail: "How your history is growing, and partner requests", icon: "progress" },
  rewards: { href: "/merchant/rewards", label: "Rewards", detail: "Points, cash rewards and badges", icon: "gift" },
  reviews: { href: "/merchant/reviews", label: "Records to check", detail: "Confirm or correct what needs your attention", icon: "alert" },
  sources: { href: "/merchant/sources", label: "Partner connections and missing months", detail: "Bring in partner records, say which months are complete", icon: "truck" },
  report: { href: "/merchant/report", label: "My detailed report", detail: "The full explanation of your assessment", icon: "file" },
  passport: { href: "/merchant/passport", label: "Snapshots and sharing", detail: "Save a dated copy and choose who sees it", icon: "shield" },
  detailed: { href: "/merchant/transactions", label: "Detailed records", detail: "Technical view of every record and its sources", icon: "search" },
};

export function RecordsList({ only = ["reviews", "sources", "report", "passport", "detailed"] }: { only?: RecordLink[] }) {
  return (
    <ul className="divide-y divide-line overflow-hidden rounded-2xl border border-line bg-paper">
      {only.map((k) => {
        const r = LINKS[k];
        return (
          <li key={r.href}>
            <Link href={r.href} className="flex min-h-14 items-center gap-3 px-4 py-3 no-underline transition-colors duration-150 hover:bg-[#f5f2e2]">
              <Icon name={r.icon} size={20} className="text-teal-ink" />
              <span className="min-w-0 flex-1"><span className="block font-bold text-ink">{r.label}</span><span className="block text-sm text-ink-muted">{r.detail}</span></span>
              <Icon name="chevronRight" size={18} className="text-ink-muted" />
            </Link>
          </li>
        );
      })}
    </ul>
  );
}
