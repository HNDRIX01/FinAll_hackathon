"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";
import { api, clearSession, ROLE_HOME, type Me, type Role } from "@/lib/api";

// Ordinary users get a short, everyday navigation. The detailed Phase 1 analytics are a deliberate
// secondary flow (Financial Progress / Profile -> "My detailed report"), never the home screen.
const NAV: Record<Role, { href: string; label: string }[]> = {
  merchant: [
    { href: "/merchant", label: "Home" },
    { href: "/merchant/pay", label: "Pay" },
    { href: "/merchant/save", label: "Save" },
    { href: "/merchant/missions", label: "Missions" },
    { href: "/merchant/progress", label: "Financial progress" },
    { href: "/merchant/profile", label: "Profile" },
  ],
  institution: [{ href: "/institution", label: "Access requests & reports" }],
  reviewer: [{ href: "/reviewer", label: "Review queue" }],
  analyst: [{ href: "/analyst", label: "Authorized analyst workspace" }],
  sponsor: [{ href: "/sponsor", label: "Campaigns" }],
  demo_admin: [{ href: "/demo", label: "Demo controls" }],
};

const SUBTITLE: Record<Role, string> = {
  merchant: "everyday finance · working name",
  institution: "partner portal · consent-based reports",
  reviewer: "operator review",
  analyst: "financial analyst · purpose-bound access",
  sponsor: "sponsor campaigns · aggregate metrics only",
  demo_admin: "demo operator · simulated clock and scenarios",
};

export function Shell({ role, active, children }: { role: Role; active: string; children: (me: Me) => ReactNode }) {
  const router = useRouter();
  const [me, setMe] = useState<Me | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api<Me>("/me")
      .then((m) => {
        if (m.role !== role) router.replace(ROLE_HOME[m.role] ?? "/");
        else setMe(m);
      })
      .catch(() => {
        setError("Please sign in");
        router.replace("/");
      });
  }, [role, router]);

  return (
    <div className="min-h-screen bg-slate-50">
      <div className="bg-amber-100 px-4 py-1 text-center text-xs text-amber-900">
        SYNTHETIC DEMO — simulated wallet, rewards, partners and time; fictional data. No real money moves. Not a credit decision system.
      </div>
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-4 px-4 py-3">
          <Link href={ROLE_HOME[role]} className="text-lg font-bold text-emerald-800">Inclusion</Link>
          <span className="text-xs text-slate-500">{SUBTITLE[role]}</span>
          <nav aria-label="Main" className="flex flex-wrap gap-1">
            {NAV[role].map((n) => (
              <Link key={n.href} href={n.href} aria-current={n.href === active ? "page" : undefined}
                className={`rounded px-3 py-1.5 text-sm ${n.href === active ? "bg-emerald-800 text-white" : "text-slate-700 hover:bg-slate-100"}`}>
                {n.label}
              </Link>
            ))}
          </nav>
          <div className="ml-auto flex items-center gap-3 text-sm">
            {me && <span className="text-slate-600">{me.merchant?.display_name?.split(" (")[0] ?? me.institution?.name ?? me.display_name}</span>}
            <button className="text-slate-500 underline" onClick={() => { clearSession(); router.replace("/"); }}>Sign out</button>
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-6xl p-4">
        {me ? children(me) : <p className="text-sm text-slate-500">{error ?? "Loading…"}</p>}
      </main>
    </div>
  );
}
