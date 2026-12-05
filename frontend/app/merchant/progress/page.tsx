"use client";

// Financial progress: the plain-language summary, partner requests that need the user's explicit
// decision, and deliberate secondary access to the user's own detailed records and report.

import Link from "next/link";
import { useState } from "react";
import { FinancialProgressCard } from "@/components/Progress";
import { Shell } from "@/components/Shell";
import { Badge, Button, Card, ErrorBox, Notice, useApi } from "@/components/ui";
import { api, type AccessRequest } from "@/lib/api";

const STATUS_TONE: Record<string, "amber" | "green" | "gray" | "red"> = {
  pending: "amber", approved: "green", declined: "gray", revoked: "red", expired: "gray",
};

function RequestCard({ r, onChange }: { r: AccessRequest; onChange: () => void }) {
  const [scope, setScope] = useState<string[]>(r.scope.map((s) => s.item));
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  async function act(path: string, json: unknown) {
    setBusy(true); setError(null);
    try { await api(`/consent/requests/${r.id}/${path}`, { method: "POST", json }); onChange(); }
    catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  }
  return (
    <li className="rounded border border-slate-200 p-3 text-sm">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="font-medium">{r.institution.name} {r.institution.verified && <Badge tone="violet">verified partner (demo)</Badge>}</p>
        <Badge tone={STATUS_TONE[r.status] ?? "gray"}>{r.status}</Badge>
      </div>
      <p className="mt-1"><span className="text-slate-500">Purpose:</span> {r.purpose}</p>
      <p><span className="text-slate-500">Access for:</span> {r.duration_days} days{r.access_expires_at ? ` (until ${r.access_expires_at.slice(0, 10)})` : ""}</p>
      {r.status === "pending" ? (
        <fieldset className="mt-2">
          <legend className="text-slate-500">They ask to see (untick what you do not want to share):</legend>
          {r.scope.map((s) => (
            <label key={s.item} className="mt-1 flex items-center gap-2">
              <input type="checkbox" checked={scope.includes(s.item)}
                onChange={(e) => setScope(e.target.checked ? [...scope, s.item] : scope.filter((x) => x !== s.item))} />
              {s.label}
            </label>
          ))}
          <p className="mt-1 text-xs text-slate-500">Answer by {r.respond_by.slice(0, 10)}. Nothing is shared unless you approve.</p>
          <div className="mt-2 flex gap-2">
            <Button disabled={busy || scope.length === 0} onClick={() => act("approve", { scope_items: scope })}>Approve</Button>
            <Button variant="secondary" disabled={busy} onClick={() => act("decline", {})}>Decline</Button>
          </div>
        </fieldset>
      ) : (
        <p className="mt-1"><span className="text-slate-500">Shared:</span> {(r.approved_scope ?? []).map((s) => s.label).join("; ") || "nothing"}</p>
      )}
      {r.status === "approved" && (
        <div className="mt-2">
          <Button variant="danger" disabled={busy} onClick={() => act("revoke", {})}>Stop access</Button>
          <p className="mt-1 text-xs text-slate-500">{r.revocation_note}</p>
        </div>
      )}
      <ErrorBox error={error} />
    </li>
  );
}

function ProgressPage() {
  const reqs = useApi<AccessRequest[]>("/consent/requests");
  const pending = (reqs.data ?? []).filter((r) => r.status === "pending");
  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <div className="flex flex-col gap-4">
        <FinancialProgressCard />
        <Card title="My records and report">
          <p className="text-sm text-slate-700">Everything about your history stays yours. Open the details when you need them:</p>
          <ul className="mt-2 flex flex-col gap-1 text-sm">
            <li><Link className="text-emerald-800 underline" href="/merchant/reviews">Records to check and correct</Link></li>
            <li><Link className="text-emerald-800 underline" href="/merchant/transactions">All my recorded transactions</Link></li>
            <li><Link className="text-emerald-800 underline" href="/merchant/sources">Uploads, partner connections and missing months</Link></li>
            <li><Link className="text-emerald-800 underline" href="/merchant/report">My detailed report</Link> <span className="text-xs text-slate-500">(technical view)</span></li>
            <li><Link className="text-emerald-800 underline" href="/merchant/passport">Snapshots, download and sharing with a partner</Link></li>
          </ul>
        </Card>
      </div>
      <Card title="Partner requests" actions={pending.length > 0 ? <Badge tone="amber">{pending.length} waiting</Badge> : undefined}>
        <Notice tone="gray">A partner can only see your report if you approve, for the purpose, items and time you accept. You can stop access at any time.</Notice>
        <ErrorBox error={reqs.error} />
        <ul className="mt-3 flex flex-col gap-2">{(reqs.data ?? []).map((r) => <RequestCard key={r.id} r={r} onChange={reqs.reload} />)}</ul>
        {reqs.data?.length === 0 && <p className="mt-2 text-sm text-slate-500">No partner has asked for your report.</p>}
      </Card>
    </div>
  );
}

export default function FinancialProgressPage() {
  return <Shell role="merchant" active="/merchant/progress">{() => <ProgressPage />}</Shell>;
}
