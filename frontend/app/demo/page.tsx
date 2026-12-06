"use client";

// Demo operator controls (demo mode only): monotonic demo clock and predeclared scenarios. No
// impersonation; ordinary users never see or call these endpoints.

import { useState } from "react";
import { Shell } from "@/components/Shell";
import { Button, Card, ErrorBox, Field, Notice, inputCls, useApi } from "@/components/ui";
import { api, postIdem } from "@/lib/api";

type DemoState = {
  clock: { demo_now_utc: string; demo_date_tunis: string; real_date_tunis: string; offset_days: number; label: string };
  users: { user_id: number; display_name: string; email: string }[];
};

function Controls() {
  const st = useApi<DemoState>("/admin/demo/state");
  const [userId, setUserId] = useState<number | null>(null);
  const [amount, setAmount] = useState("40");
  const [reference, setReference] = useState("ORDER-1001");
  const [from, setFrom] = useState("INC-DEMO-CUSTOMER");
  const [refundId, setRefundId] = useState("");
  const [refundAmount, setRefundAmount] = useState("25");
  const [learnEmail, setLearnEmail] = useState("merchant.a@demo.inclusion.test");
  const [msg, setMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const uid = userId ?? st.data?.users[0]?.user_id ?? null;
  const millimes = (v: string) => Math.round(Number(v.replace(",", ".")) * 1000);

  async function run(label: string, fn: () => Promise<unknown>) {
    setError(null); setMsg(null);
    try { const out = await fn(); setMsg(`${label}: ${JSON.stringify(out).slice(0, 300)}`); st.reload(); } catch (e) { setError((e as Error).message); }
  }
  return (
    <div className="flex flex-col gap-4">
      {st.data && <Notice tone="amber">{st.data.clock.label}. Demo date <b>{st.data.clock.demo_date_tunis}</b> (real {st.data.clock.real_date_tunis}, +{st.data.clock.offset_days} days). The clock only moves forward.</Notice>}
      <ErrorBox error={st.error ?? error} />
      {msg && <Notice tone="green">{msg}</Notice>}
      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="Demo clock">
          <div className="flex flex-wrap gap-2">
            <Button onClick={() => run("Advanced 1 day", () => api("/admin/demo/advance-clock", { method: "POST", json: { days: 1 } }))}>+1 day</Button>
            <Button onClick={() => run("Advanced 1 month", () => api("/admin/demo/advance-clock", { method: "POST", json: { months: 1 } }))}>+1 month</Button>
          </div>
          <p className="mt-2 text-xs text-slate-500">Advancing closes savings months that ended and releases held rewards. Phase 1 assessments keep the real date.</p>
        </Card>
        <Card title="Demo user">
          <Field label="Scenario target">
            <select className={inputCls} value={uid ?? ""} onChange={(e) => setUserId(Number(e.target.value))}>
              {(st.data?.users ?? []).map((u) => <option key={u.user_id} value={u.user_id}>{u.display_name}</option>)}
            </select>
          </Field>
        </Card>
        <Card title="Incoming payment">
          <div className="flex flex-wrap items-end gap-2">
            <Field label="From">
              <select className={inputCls} value={from} onChange={(e) => setFrom(e.target.value)}>
                <option value="INC-DEMO-CUSTOMER">Registered customer (sale)</option>
                <option value="INC-DEMO-FRIEND">Friend (gift)</option>
              </select>
            </Field>
            <Field label="Amount (DT)"><input className={`${inputCls} w-24`} value={amount} onChange={(e) => setAmount(e.target.value)} /></Field>
            <Field label="Sale reference"><input className={inputCls} value={reference} onChange={(e) => setReference(e.target.value)} /></Field>
            <Button disabled={!uid} onClick={() => run("Payment received", () => postIdem("/admin/demo/scenario/customer-payment", { user_id: uid, amount_millimes: millimes(amount), reference: reference || undefined, from_account: from }))}>Send to user</Button>
          </div>
        </Card>
        <Card title="Top-up (demo funds, not income)">
          <div className="flex flex-wrap items-end gap-2">
            <Field label="Amount (DT)"><input className={`${inputCls} w-24`} value={amount} onChange={(e) => setAmount(e.target.value)} /></Field>
            <Button disabled={!uid} onClick={() => run("Topped up", () => postIdem("/admin/demo/scenario/top-up", { user_id: uid, amount_millimes: millimes(amount) }))}>Top up</Button>
          </div>
        </Card>
        <Card title="Learning challenge (demo shortcut)">
          <div className="flex flex-wrap items-end gap-2">
            <Field label="User email"><input className={`${inputCls} w-64`} value={learnEmail} onChange={(e) => setLearnEmail(e.target.value)} /></Field>
            <Button onClick={() => run("Learning progress", () => api("/admin/demo/learning-progress", { method: "POST", json: { email: learnEmail, days: 29 } }))}>Set to 29 of 30 days</Button>
          </div>
          <p className="mt-2 text-xs text-slate-500">Fills earlier days (labelled demo-seeded) so the user can answer day 30 in the app and receive the one-time 5 DT simulated reward. Demo mode only; it cannot credit day 30.</p>
        </Card>
        <Card title="Shop refund">
          <div className="flex flex-wrap items-end gap-2">
            <Field label="Transfer id" hint="Receipt no. shown on the user's receipt"><input className={`${inputCls} w-24`} value={refundId} onChange={(e) => setRefundId(e.target.value.replace(/\D/g, ""))} /></Field>
            <Field label="Amount (DT)"><input className={`${inputCls} w-24`} value={refundAmount} onChange={(e) => setRefundAmount(e.target.value)} /></Field>
            <Button disabled={!refundId} onClick={() => run("Refunded", () => postIdem("/admin/demo/scenario/refund", { transfer_id: Number(refundId), amount_millimes: millimes(refundAmount) }))}>Refund</Button>
          </div>
        </Card>
      </div>
    </div>
  );
}

export default function DemoPage() {
  return <Shell role="demo_admin" active="/demo" title="Demo controls" intro="Move the demo clock and play scenarios. Simulated only.">{() => <Controls />}</Shell>;
}
