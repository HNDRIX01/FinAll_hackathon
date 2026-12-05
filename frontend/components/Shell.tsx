"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";
import { api, clearSession, type Me } from "@/lib/api";

const NAV: Record<string, { href: string; label: string }[]> = {
  merchant: [
    { href: "/merchant", label: "Dashboard" },
    { href: "/merchant/sources", label: "Sources & imports" },
    { href: "/merchant/transactions", label: "Historique financier" },
    { href: "/merchant/reviews", label: "Reviews" },
    { href: "/merchant/passport", label: "Passport & sharing" },
  ],
  institution: [{ href: "/institution", label: "Granted passports" }],
  reviewer: [{ href: "/reviewer", label: "Review queue" }],
};

export function Shell({ role, active, children }: { role: Me["role"]; active: string; children: (me: Me) => ReactNode }) {
  const router = useRouter();
  const [me, setMe] = useState<Me | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api<Me>("/me")
      .then((m) => {
        if (m.role !== role) router.replace(m.role === "merchant" ? "/merchant" : `/${m.role}`);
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
        SYNTHETIC DEMO — simulated partners, simulated in-app payments and fictional data. Not a credit decision system.
      </div>
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center gap-4 px-4 py-3">
          <Link href="/" className="text-lg font-bold text-slate-900">Inclusion</Link>
          <span className="text-xs text-slate-500">financial passport · working name</span>
          <nav className="flex flex-wrap gap-1">
            {(NAV[role] ?? []).map((n) => (
              <Link key={n.href} href={n.href}
                className={`rounded px-2 py-1 text-sm ${n.href === active ? "bg-slate-900 text-white" : "text-slate-700 hover:bg-slate-100"}`}>
                {n.label}
              </Link>
            ))}
          </nav>
          <div className="ml-auto flex items-center gap-3 text-sm">
            {me && <span className="text-slate-600">{me.merchant?.display_name ?? me.institution?.name ?? me.display_name}</span>}
            <button className="text-slate-500 underline" onClick={() => { clearSession(); router.replace("/"); }}>Sign out</button>
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-7xl p-4">
        {me ? children(me) : <p className="text-sm text-slate-500">{error ?? "Loading…"}</p>}
      </main>
    </div>
  );
}
