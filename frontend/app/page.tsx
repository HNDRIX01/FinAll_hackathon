"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import { ErrorBox } from "@/components/ui";
import { Icon } from "@/components/Icon";
import { login, ROLE_HOME, type Role } from "@/lib/api";

const DEMO_ACCOUNTS = [
  { email: "merchant.a@demo.inclusion.test", label: "Boutique Yasmine — everyday user" },
  { email: "merchant.b@demo.inclusion.test", label: "Atelier Nour — artisan" },
  { email: "merchant.c@demo.inclusion.test", label: "Epicerie Salem — shop" },
  { email: "farmer.d@demo.inclusion.test", label: "Ferme Zitouna — seasonal farmer" },
  { email: "analyst@demo.inclusion.test", label: "Financial analyst" },
  { email: "institution.a@demo.inclusion.test", label: "Institution A — verified" },
  { email: "institution.b@demo.inclusion.test", label: "Institution B — verified" },
  { email: "institution.c@demo.inclusion.test", label: "Institution C — unverified" },
  { email: "sponsor@demo.inclusion.test", label: "Sponsor campaign manager" },
  { email: "demo.admin@demo.inclusion.test", label: "Demo operator" },
  { email: "reviewer@demo.inclusion.test", label: "Operator reviewer" },
];

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState(DEMO_ACCOUNTS[0].email);
  const [password, setPassword] = useState("demo1234");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    setBusy(true);
    setError(null);
    try {
      const out = await login(email, password);
      router.push(ROLE_HOME[out.role as Role] ?? "/");
    } catch (e) {
      const message = (e as Error).message;
      setError(
        /401|invalid|credential/i.test(message)
          ? "That email and password do not match. Every demo account uses the password demo1234."
          : `${message}. Check that the Inclusion server is running, then try again.`,
      );
      setBusy(false);
    }
  }

  return (
    <main className="grid min-h-screen bg-ivory font-sans min-[801px]:grid-cols-[1.07fr_0.93fr]">
      <section className="flex min-h-[calc(100vh-1rem)] flex-col px-6 py-6 sm:px-10 min-[801px]:min-h-screen min-[801px]:px-[clamp(2rem,6vw,6.5rem)] min-[801px]:py-10">
        <div className="flex items-center justify-between gap-4">
          <Link href="/" aria-label="Inclusion home" className="inline-flex items-center gap-2.5 text-2xl font-extrabold tracking-[-0.07em] text-navy no-underline">
            <span className="grid size-9 place-items-center rounded-lg bg-navy font-serif text-[1.7rem] italic leading-none tracking-[-0.16em] text-ivory">
              i<span className="text-crimson">.</span>
            </span>
            <span>inclusion<span className="text-crimson">.</span></span>
          </Link>
          <span className="hidden text-right text-[.65rem] font-bold tracking-[.13em] text-ink-muted sm:block">
            MADE FOR EVERYDAY LIFE <span className="mx-1 text-crimson">/</span> TUNISIA
          </span>
          <a href="#sign-in" className="inline-flex items-center gap-1 text-sm font-bold text-navy no-underline sm:hidden">
            Sign in <Icon name="arrowRight" size={15} />
          </a>
        </div>

        <div className="my-auto max-w-xl py-14 min-[801px]:py-16">
          <p className="flex items-center gap-3 text-[.65rem] font-bold tracking-[.13em] text-slate-teal">
            <span className="h-0.5 w-8 bg-crimson" />
            YOUR EVERYDAY FINANCIAL COMPANION
          </p>
          <h1 className="mt-7 font-serif text-[clamp(3.4rem,7vw,5.5rem)] font-normal leading-[1.05] tracking-[-.055em] text-navy">
            Small steps.
            <br />
            <em className="text-slate-teal">More possibilities.</em>
          </h1>
          <p className="mt-6 max-w-md text-base leading-[1.7] text-ink-muted">
            A simpler way to manage your money, recognize your progress, and make space for what comes next.
          </p>
          <div className="my-9 h-px bg-line" />
          <div className="grid gap-5">
            <div className="flex items-center gap-4">
              <span className="grid size-11 shrink-0 place-items-center rounded-xl border border-slate-200 text-slate-teal">
                <Icon name="wallet" size={19} />
              </span>
              <span>
                <strong className="block text-sm text-navy">Everyday, made simpler</strong>
                <small className="mt-0.5 block text-[.8rem] text-ink-muted">Explore payments and savings at your pace.</small>
              </span>
            </div>
            <div className="flex items-center gap-4">
              <span className="grid size-11 shrink-0 place-items-center rounded-xl border border-slate-200 text-slate-teal">
                <Icon name="progress" size={19} />
              </span>
              <span>
                <strong className="block text-sm text-navy">Let your progress add up</strong>
                <small className="mt-0.5 block text-[.8rem] text-ink-muted">Bring your financial activity together.</small>
              </span>
            </div>
            <div className="flex items-center gap-4">
              <span className="grid size-11 shrink-0 place-items-center rounded-xl border border-slate-200 text-slate-teal">
                <Icon name="shield" size={19} />
              </span>
              <span>
                <strong className="block text-sm text-navy">Always your choice</strong>
                <small className="mt-0.5 block text-[.8rem] text-ink-muted">Decide if and when to share your report.</small>
              </span>
            </div>
          </div>
        </div>
        <div className="hidden justify-between gap-4 text-[.65rem] font-bold tracking-[.13em] text-ink-muted min-[801px]:flex">
          <span>FINANCIAL INCLUSION, FOR EVERYONE.</span>
          <span>INCLUSION / TUNISIA</span>
        </div>
      </section>

      <section id="sign-in" aria-labelledby="sign-in-title" className="flex scroll-mt-4 flex-col items-center justify-center gap-8 bg-navy px-6 py-10 text-ivory sm:px-10 min-[801px]:px-[clamp(1.5rem,5vw,5rem)]">
        <div className="flex w-full max-w-[29rem] items-center justify-between text-[.65rem] font-bold tracking-[.13em] text-ivory/90">
          <span>WELCOME TO INCLUSION</span>
          <Icon name="arrowRight" size={18} />
        </div>
        <div className="w-full max-w-[29rem] rounded-2xl bg-paper p-7 text-navy shadow-[0_18px_50px_rgba(35,51,84,0.15)] sm:p-10">
          <div className="flex items-center gap-2 text-[.65rem] font-extrabold tracking-[.13em] text-slate-teal">
            <span className="size-[.45rem] rounded-full bg-slate-teal" />
            SYNTHETIC DEMO
          </div>
          <h2 id="sign-in-title" className="mt-6 font-serif text-4xl font-normal leading-tight tracking-[-.04em] text-navy">
            Let&apos;s get started.
          </h2>
          <p className="mt-2 text-sm leading-relaxed text-ink-muted">Choose a demo account to explore Inclusion.</p>
          <form onSubmit={submit} className="mt-8 flex flex-col gap-2.5">
            <label htmlFor="account" className="mt-2 text-[.8rem] font-bold text-navy">Demo account</label>
            <select
              id="account"
              name="email"
              autoComplete="username"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              className="min-h-12 w-full rounded-lg border border-slate-300 bg-white px-3.5 py-3 text-sm text-navy"
            >
              {DEMO_ACCOUNTS.map((account) => (
                <option key={account.email} value={account.email}>{account.label}</option>
              ))}
            </select>
            <label htmlFor="password" className="mt-2 text-[.8rem] font-bold text-navy">Password</label>
            <input
              id="password"
              name="password"
              type="password"
              autoComplete="current-password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              className="min-h-12 w-full rounded-lg border border-slate-300 bg-white px-3.5 py-3 text-sm text-navy"
            />
            <p className="text-xs text-ink-muted">Demo password: <strong>demo1234</strong></p>
            <ErrorBox error={error} />
            <button
              type="submit"
              disabled={busy}
              className="mt-3 flex min-h-[3.2rem] items-center justify-between rounded-lg bg-crimson px-4 py-3 text-sm font-bold text-white transition-colors hover:bg-crimson-hover focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white disabled:cursor-wait disabled:opacity-60"
            >
              {busy ? "Signing in…" : "Sign in to your account"}
              <Icon name="arrowRight" size={18} />
            </button>
          </form>
          <div className="mt-6 flex gap-2.5 border-t border-line pt-5 text-xs leading-relaxed text-ink-muted">
            <Icon name="check" size={16} className="mt-0.5 text-slate-teal" />
            <p>All accounts and balances are fictional. No real money moves.</p>
          </div>
        </div>
        <p className="text-center text-[.65rem] tracking-[.04em] text-ivory/85">A little more confidence, one step at a time.</p>
      </section>
    </main>
  );
}
