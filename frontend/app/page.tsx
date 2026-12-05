"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { Button, Card, ErrorBox, Field, inputCls } from "@/components/ui";
import { login, ROLE_HOME, type Role } from "@/lib/api";

const DEMO_ACCOUNTS = [
  { email: "merchant.a@demo.inclusion.test", label: "Boutique Yasmine — everyday user (golden persona, 300 DT demo wallet)" },
  { email: "merchant.b@demo.inclusion.test", label: "Atelier Nour — artisan (other user)" },
  { email: "merchant.c@demo.inclusion.test", label: "Epicerie Salem — shop, self-reported records only" },
  { email: "farmer.d@demo.inclusion.test", label: "Ferme Zitouna — seasonal olive farmer" },
  { email: "analyst@demo.inclusion.test", label: "Financial analyst — purpose-bound detailed view" },
  { email: "institution.a@demo.inclusion.test", label: "Institution A — verified bank partner" },
  { email: "institution.b@demo.inclusion.test", label: "Institution B — verified microfinance partner" },
  { email: "institution.c@demo.inclusion.test", label: "Institution C — unverified fintech (requests refused)" },
  { email: "sponsor@demo.inclusion.test", label: "Sponsor campaign manager — aggregate metrics only" },
  { email: "demo.admin@demo.inclusion.test", label: "Demo operator — demo clock and scenarios" },
  { email: "reviewer@demo.inclusion.test", label: "Operator reviewer — evidence review queue" },
];

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState(DEMO_ACCOUNTS[0].email);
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
      setError((e as Error).message);
      setBusy(false);
    }
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <div className="bg-amber-100 px-4 py-1 text-center text-xs text-amber-900">
        SYNTHETIC DEMO — all people, shops, partners, sponsors, balances and rewards are fictional. No real money moves.
      </div>
      <main className="mx-auto grid max-w-5xl gap-6 p-6 md:grid-cols-2">
        <div>
          <h1 className="text-3xl font-bold text-emerald-800">Inclusion</h1>
          <p className="text-sm text-slate-500">working name (formerly BASMA · بصمة)</p>
          <p className="mt-4 text-lg text-slate-800">Pay, save and grow — and make your real activity count.</p>
          <p className="mt-3 text-sm text-slate-700">
            An everyday financial platform for people and small businesses in Tunisia with limited formal financial
            history: a simple simulated wallet, savings goals, rewarding missions and short lessons. Your existing records —
            courier payouts, supplier invoices, ledgers and in-app payments — become a verified history that you can share
            with a partner, only if you choose.
          </p>
          <ul className="mt-3 list-disc pl-5 text-sm text-slate-700">
            <li>Simple home: balance, payments, savings, missions and a plain-language progress card.</li>
            <li>Detailed financial analysis is for authorized analysts, and for partners only after your explicit consent.</li>
            <li>Points and rewards never change your financial assessment. AI suggests; rules decide.</li>
          </ul>
        </div>
        <Card title="Sign in (demo accounts)">
          <div className="flex flex-col gap-3">
            <Field label="Account">
              <select className={inputCls} value={email} onChange={(e) => setEmail(e.target.value)}>
                {DEMO_ACCOUNTS.map((a) => <option key={a.email} value={a.email}>{a.label}</option>)}
              </select>
            </Field>
            <Field label="Password" hint="All demo accounts use the public demo password demo1234">
              <input className={inputCls} type="password" value={password} onChange={(e) => setPassword(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && submit()} />
            </Field>
            <ErrorBox error={error} />
            <Button onClick={submit} disabled={busy}>{busy ? "Signing in…" : "Sign in"}</Button>
          </div>
        </Card>
      </main>
    </div>
  );
}
