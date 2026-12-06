"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { Icon, type IconName } from "@/components/Icon";
import { Button, ErrorBox, Field, inputCls } from "@/components/ui";
import { login, ROLE_HOME, type Role } from "@/lib/api";

const EVERYDAY = [
  { email: "merchant.a@demo.inclusion.test", label: "Boutique Yasmine: online shop, 300 DT demo wallet" },
  { email: "merchant.b@demo.inclusion.test", label: "Atelier Nour: artisan" },
  { email: "merchant.c@demo.inclusion.test", label: "Epicerie Salem: shop with self-reported records" },
  { email: "farmer.d@demo.inclusion.test", label: "Ferme Zitouna: seasonal olive farm" },
];
const PROFESSIONAL = [
  { email: "analyst@demo.inclusion.test", label: "Financial analyst: purpose-bound detailed view" },
  { email: "institution.a@demo.inclusion.test", label: "Institution A: verified bank partner" },
  { email: "institution.b@demo.inclusion.test", label: "Institution B: verified microfinance partner" },
  { email: "institution.c@demo.inclusion.test", label: "Institution C: unverified fintech (refused)" },
  { email: "sponsor@demo.inclusion.test", label: "Sponsor: campaign budgets and totals" },
  { email: "demo.admin@demo.inclusion.test", label: "Demo operator: clock and scenarios" },
  { email: "reviewer@demo.inclusion.test", label: "Operator reviewer: evidence review queue" },
];

const CAN: { icon: IconName; title: string; text: string }[] = [
  { icon: "send", title: "Send and receive money", text: "Pay shops and people from your phone, with a receipt every time." },
  { icon: "save", title: "Save a little each month", text: "Choose an amount you can afford. Take it back whenever you need it." },
  { icon: "missions", title: "Earn rewards for good habits", text: "Missions give points, and sometimes cash, for things you already do." },
  { icon: "shield", title: "Build a history you control", text: "Your records become proof of your activity. Nobody sees them unless you say yes." },
];

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState(EVERYDAY[0].email);
  const [password, setPassword] = useState("demo1234");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit() {
    setBusy(true);
    setError(null);
    try {
      const out = await login(email, password);
      router.push(ROLE_HOME[out.role as Role] ?? "/");
    } catch (e) {
      const msg = (e as Error).message;
      setError(/401|invalid|credential/i.test(msg) ? "That email and password do not match. Every demo account uses the password demo1234." : `${msg}. Check that the Inclusion server is running, then try again.`);
      setBusy(false);
    }
  }

  return (
    <div className="min-h-screen bg-ivory text-ink">
      <main className="mx-auto grid max-w-6xl gap-8 px-5 py-8 sm:px-8 lg:grid-cols-[1.1fr_0.9fr] lg:grid-rows-[auto_1fr] lg:gap-x-16 lg:gap-y-8 lg:py-16">
        <div className="flex flex-col gap-6 max-lg:order-1 lg:col-start-1 lg:row-start-1">
          <div className="flex items-center gap-2 text-2xl font-extrabold tracking-[-0.02em] text-navy">
            <span aria-hidden className="grid h-9 w-9 place-items-center rounded-xl bg-crimson text-lg text-white">i</span>Inclusion
          </div>
          <div>
            <h1 className="max-w-xl text-[2.25rem] font-extrabold leading-[1.08] tracking-[-0.03em] text-navy sm:text-[3rem]">Pay, save and grow. Make your real activity count.</h1>
            <p className="mt-3 max-w-xl text-[1.0625rem] text-ink-muted">An everyday money app for people and small businesses in Tunisia who have little formal financial history.</p>
          </div>
        </div>
        <section aria-labelledby="can-do" className="max-lg:order-3 lg:col-start-1 lg:row-start-2">
          <h2 id="can-do" className="sr-only">What you can do</h2>
          <ul className="grid gap-4 sm:grid-cols-2">
            {CAN.map((c) => (
              <li key={c.title} className="flex gap-3">
                <span className="grid h-10 w-10 shrink-0 place-items-center rounded-full bg-emerald-50 text-teal-ink"><Icon name={c.icon} size={20} /></span>
                <span className="min-w-0">
                  <span className="block font-bold text-ink">{c.title}</span>
                  <span className="block text-[0.9375rem] text-ink-muted">{c.text}</span>
                </span>
              </li>
            ))}
          </ul>
        </section>

        <section aria-labelledby="signin" className="max-lg:order-2 lg:col-start-2 lg:row-span-2 lg:row-start-1 self-start rounded-[1.375rem] border border-line bg-paper p-5 shadow-[0_12px_32px_-22px_rgba(42,53,80,0.5)] sm:p-7">
          <h2 id="signin" className="text-xl font-extrabold text-navy">Sign in to the demo</h2>
          <p className="mt-1 text-[0.9375rem] text-ink-muted">Everything here is simulated: people, shops, partners, balances and rewards. No real money moves.</p>
          <form noValidate onSubmit={(e) => { e.preventDefault(); submit(); }} className="mt-5 flex flex-col gap-4">
            <Field label="Demo account">
              <select name="email" autoComplete="username" className={`${inputCls} w-full`} value={email} onChange={(e) => setEmail(e.target.value)}>
                <optgroup label="Everyday users">
                  {EVERYDAY.map((a) => <option key={a.email} value={a.email}>{a.label}</option>)}
                </optgroup>
                <optgroup label="Professional areas">
                  {PROFESSIONAL.map((a) => <option key={a.email} value={a.email}>{a.label}</option>)}
                </optgroup>
              </select>
            </Field>
            <Field label="Password" hint="Every demo account uses the password demo1234.">
              <input name="password" className={`${inputCls} w-full`} type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} />
            </Field>
            <ErrorBox error={error} />
            <Button type="submit" variant="cta" size="lg" disabled={busy}>{busy ? "Signing in…" : "Sign in"}</Button>
          </form>
          <p className="mt-5 border-t border-line pt-4 text-sm text-ink-muted">Points and rewards never change your financial assessment. Partners see your report only after you approve.</p>
        </section>
      </main>
    </div>
  );
}
