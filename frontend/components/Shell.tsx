"use client";

// App shell. Ordinary users: a short top bar and a five-tab bottom bar on phones (thumb reach), a sidebar on
// desktop. Five everyday destinations only (D35): Home, Pay, Save, Missions, History. Financial progress, the
// detailed report and the other secondary pages are reached from Home, History and My account, never from
// the tab bar. Other roles get the same frame with their single work area.

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";
import { api, clearSession, ROLE_HOME, type Me, type Role } from "@/lib/api";
import { displayName } from "@/lib/format";
import { Icon, type IconName } from "./Icon";
import { Loading, PageHeader } from "./ui";

type NavItem = { href: string; label: string; short?: string; icon: IconName };

const NAV: Record<Role, NavItem[]> = {
  merchant: [
    { href: "/merchant", label: "Home", icon: "home" },
    { href: "/merchant/pay", label: "Pay", icon: "send" },
    { href: "/merchant/save", label: "Save", icon: "save" },
    { href: "/merchant/missions", label: "Missions", icon: "missions" },
    { href: "/merchant/records", label: "History", icon: "history" },
  ],
  institution: [{ href: "/institution", label: "Access requests & reports", icon: "shield" }],
  reviewer: [{ href: "/reviewer", label: "Review queue", icon: "file" }],
  analyst: [{ href: "/analyst", label: "Analyst workspace", icon: "file" }],
  sponsor: [{ href: "/sponsor", label: "Campaigns", icon: "missions" }],
  demo_admin: [{ href: "/demo", label: "Demo controls", icon: "clock" }],
};

const AREA: Record<Role, string> = {
  merchant: "Everyday wallet",
  institution: "Partner portal",
  reviewer: "Operator review",
  analyst: "Analyst workspace",
  sponsor: "Sponsor campaigns",
  demo_admin: "Demo operator",
};

function Wordmark({ href, onDark = false }: { href: string; onDark?: boolean }) {
  return (
    <Link href={href} translate="no" className={`inline-flex items-center gap-2 text-xl font-extrabold tracking-[-0.02em] no-underline ${onDark ? "text-ivory" : "text-navy"}`}>
      <span aria-hidden className="grid h-7 w-7 place-items-center rounded-lg bg-crimson text-[0.95rem] font-extrabold text-white">i</span>
      Inclusion
    </Link>
  );
}

function SimulatedTag() {
  return (
    <span className="inline-flex items-center gap-1 rounded-full border border-emerald-300 bg-emerald-50 px-2 py-0.5 text-[0.8125rem] font-semibold text-teal-ink"
      title="Synthetic demo: simulated wallet, money, partners, rewards and time. No real money moves.">
      <Icon name="info" size={14} strokeWidth={2} />Simulated money
    </span>
  );
}

export function Shell({ role, active, title, intro, actions, back, children }: {
  role: Role; active: string; title?: string; intro?: ReactNode; actions?: ReactNode;
  /** A sub-page names where "back" goes, so people always know where they are. */
  back?: { href: string; label: string };
  children: (me: Me) => ReactNode;
}) {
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

  const nav = NAV[role];
  const isUser = role === "merchant";
  const name = me ? displayName(me.merchant?.display_name ?? me.institution?.name ?? me.display_name) : "";
  const signOut = () => { clearSession(); router.replace("/"); };

  return (
    <div className="min-h-screen bg-ivory text-ink lg:grid lg:grid-cols-[15.5rem_1fr]">
      <a href="#main" className="sr-only z-50 rounded-lg bg-navy px-3 py-2 text-ivory focus:not-sr-only focus:fixed focus:left-3 focus:top-3">Skip to content</a>

      {/* Desktop sidebar */}
      <aside className="sticky top-0 hidden h-screen flex-col border-r border-line bg-[#f5f2e2] px-4 py-5 lg:flex">
        <Wordmark href={ROLE_HOME[role]} />
        <p className="mt-1 pl-9 text-sm text-ink-muted">{AREA[role]}</p>
        <nav aria-label="Main" className="mt-7 flex flex-col gap-1">
          {nav.map((n) => {
            const on = n.href === active;
            return (
              <Link key={n.href} href={n.href} aria-current={on ? "page" : undefined}
                className={`flex min-h-11 items-center gap-3 rounded-xl px-3 text-base no-underline transition-colors duration-150 ${on ? "bg-navy font-bold text-ivory" : "font-semibold text-ink hover:bg-[#ebe7d4]"}`}>
                <Icon name={n.icon} size={20} />{n.label}
              </Link>
            );
          })}
        </nav>
        <div className="mt-auto flex flex-col gap-3 border-t border-line pt-4">
          <SimulatedTag />
          {me && <p className="truncate text-[0.9375rem] font-bold text-navy" title={name}>{name}</p>}
          <div className="flex flex-col gap-1">
            {isUser && (
              <Link href="/merchant/profile" aria-current={active === "/merchant/profile" ? "page" : undefined}
                className={`flex min-h-10 items-center gap-2 rounded-lg px-2 text-[0.9375rem] no-underline ${active === "/merchant/profile" ? "font-bold text-navy" : "font-semibold text-ink-muted hover:text-ink"}`}>
                <Icon name="user" size={18} />My account
              </Link>
            )}
            <button type="button" onClick={signOut} className="flex min-h-10 items-center gap-2 rounded-lg px-2 text-left text-[0.9375rem] font-semibold text-ink-muted hover:text-ink">
              <Icon name="logout" size={18} />Sign out
            </button>
          </div>
        </div>
      </aside>

      <div className="min-w-0">
        {/* Phone and tablet top bar */}
        <header className="sticky top-0 z-30 border-b border-line bg-ivory/95 backdrop-blur-sm lg:hidden">
          <div className="mx-auto flex min-h-14 max-w-3xl flex-wrap items-center gap-x-2 gap-y-1 px-4 py-1.5">
            <Wordmark href={ROLE_HOME[role]} />
            <div className="ml-auto flex flex-wrap items-center justify-end gap-1">
              <SimulatedTag />
              {isUser ? (
                <Link href="/merchant/profile" aria-label="My account" aria-current={active === "/merchant/profile" ? "page" : undefined}
                  className={`grid h-11 w-11 place-items-center rounded-full ${active === "/merchant/profile" ? "bg-navy text-ivory" : "text-navy hover:bg-[#ebe7d4]"}`}>
                  <Icon name="user" size={22} />
                </Link>
              ) : (
                <button type="button" onClick={signOut} aria-label="Sign out" className="grid h-11 w-11 place-items-center rounded-full text-navy hover:bg-[#ebe7d4]">
                  <Icon name="logout" size={22} />
                </button>
              )}
            </div>
          </div>
          {!isUser && <p className="mx-auto max-w-3xl px-4 pb-2 text-sm font-semibold text-ink-muted">{AREA[role]}</p>}
        </header>

        <main id="main" tabIndex={-1} className={`mx-auto w-full max-w-6xl px-4 pt-5 focus:outline-none sm:px-6 lg:px-10 lg:pt-8 ${isUser ? "pb-28 lg:pb-12" : "pb-12"}`}>
          {me ? (
            <>
              {back && (
                <Link href={back.href} className="-ml-1 mb-2 inline-flex min-h-10 items-center gap-1 rounded-lg px-1 text-[0.9375rem] font-bold text-teal-ink no-underline hover:underline">
                  <Icon name="chevronLeft" size={18} strokeWidth={2} />{back.label}
                </Link>
              )}
              {title && <PageHeader title={title} intro={intro} actions={actions} />}
              {children(me)}
            </>
          ) : error ? <p className="text-ink-muted">{error}</p> : <Loading label="Loading your account" />}
        </main>
      </div>

      {/* Phone bottom tabs (ordinary users) */}
      {isUser && (
        <nav aria-label="Main" className="fixed inset-x-0 bottom-0 z-30 border-t border-line bg-paper/95 pb-[env(safe-area-inset-bottom)] backdrop-blur-sm lg:hidden">
          <ul className="mx-auto grid max-w-3xl grid-cols-5">
            {nav.map((n) => {
              const on = n.href === active;
              return (
                <li key={n.href}>
                  <Link href={n.href} aria-current={on ? "page" : undefined}
                    className={`relative flex min-h-16 min-w-0 flex-col items-center justify-center gap-0.5 px-1 text-[0.8125rem] leading-tight no-underline ${on ? "font-extrabold text-navy" : "font-semibold text-ink-muted"}`}>
                    <span aria-hidden className={`absolute inset-x-4 top-0 h-[3px] rounded-b-full ${on ? "bg-crimson" : "bg-transparent"}`} />
                    <Icon name={n.icon} size={22} strokeWidth={on ? 2.1 : 1.75} />
                    <span className="max-w-full text-center hyphens-auto [overflow-wrap:anywhere]">{n.short ?? n.label}</span>
                  </Link>
                </li>
              );
            })}
          </ul>
        </nav>
      )}
    </div>
  );
}
