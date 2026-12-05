"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { Button, Card, ErrorBox, Field, inputCls } from "@/components/ui";
import { login } from "@/lib/api";

const DEMO_ACCOUNTS = [
  { email: "merchant.a@demo.inclusion.test", label: "Merchant A — online boutique (golden path, starts empty)" },
  { email: "merchant.b@demo.inclusion.test", label: "Merchant B — artisan (other tenant)" },
  { email: "merchant.c@demo.inclusion.test", label: "Merchant C — shop, self-reported only" },
  { email: "farmer.d@demo.inclusion.test", label: "Merchant D — seasonal olive farmer" },
  { email: "institution.a@demo.inclusion.test", label: "Institution A — bank" },
  { email: "institution.b@demo.inclusion.test", label: "Institution B — microfinance" },
  { email: "reviewer@demo.inclusion.test", label: "Operator reviewer" },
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
      router.push(out.role === "merchant" ? "/merchant" : `/${out.role}`);
    } catch (e) {
      setError((e as Error).message);
      setBusy(false);
    }
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <div className="bg-amber-100 px-4 py-1 text-center text-xs text-amber-900">
        SYNTHETIC DEMO — all merchants, partners, institutions and payments are fictional. No real money moves.
      </div>
      <main className="mx-auto grid max-w-5xl gap-6 p-6 md:grid-cols-2">
        <div>
          <h1 className="text-3xl font-bold text-slate-900">Inclusion</h1>
          <p className="text-sm text-slate-500">working name (formerly BASMA · بصمة)</p>
          <p className="mt-4 text-lg text-slate-800">Recover the past. Recognize the present. Build the future.</p>
          <p className="mt-3 text-sm text-slate-700">
            A financial passport for Tunisian merchants with cash-based or informal activity. Existing evidence — courier
            COD payouts, supplier invoices, stamped documents, ledgers and in-app payments — is reconstructed into a
            verified history, with a transparent evidence confidence and a separate complementary score that the merchant
            can share with an institution of their choice.
          </p>
          <ul className="mt-3 list-disc pl-5 text-sm text-slate-700">
            <li>AI (Gemini) only extracts document fields; deterministic rules verify, reconcile and score.</li>
            <li>Evidence confidence ≠ verified coverage ≠ financial score.</li>
            <li>Institutions keep their own decision; no approval, denial or loan amount is produced.</li>
          </ul>
          <div className="mt-4 rounded border border-slate-200 bg-white p-3 text-xs text-slate-600">
            <b>Roadmap (not implemented):</b> Grow — savings and digital-payment missions with capped rewards; Empower —
            Tunisian-dialect literacy and voice-to-ledger. Future rewards will rely on genuine settled events and never
            raise the score for participation alone.
          </div>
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
