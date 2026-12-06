"use client";

// Financial progress: the plain-language summary, partner requests that need the user's explicit
// decision, and deliberate secondary access to the user's own detailed records and report.

import { useState } from "react";
import { Icon } from "@/components/Icon";
import { FinancialProgressCard } from "@/components/Progress";
import { RecordsList } from "@/components/Records";
import { Shell } from "@/components/Shell";
import { Badge, Button, EmptyState, ErrorBox, Loading, Section, useApi } from "@/components/ui";
import { api, type AccessRequest } from "@/lib/api";
import { displayName } from "@/lib/format";

const STATUS: Record<string, { label: string; tone: "amber" | "green" | "gray" | "red" }> = {
  pending: { label: "Waiting for you", tone: "amber" },
  approved: { label: "Shared", tone: "green" },
  declined: { label: "Declined", tone: "gray" },
  revoked: { label: "Access stopped", tone: "red" },
  expired: { label: "Expired", tone: "gray" },
};

function RequestPanel({ r, onChange }: { r: AccessRequest; onChange: () => void }) {
  const [scope, setScope] = useState<string[]>(r.scope.map((s) => s.item));
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState<string | null>(null);
  const [confirmStop, setConfirmStop] = useState(false);
  const st = STATUS[r.status] ?? { label: r.status, tone: "gray" as const };
  async function act(path: string, json: unknown, message: string) {
    setBusy(true); setError(null);
    try { await api(`/consent/requests/${r.id}/${path}`, { method: "POST", json }); setDone(message); onChange(); }
    catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  }
  const name = displayName(r.institution.name);
  return (
    <li className="flex flex-col gap-3 p-4 sm:p-5">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0">
          <h3 className="text-[1.0625rem] font-bold text-ink">{name}</h3>
          {r.institution.verified && <p className="flex items-center gap-1 text-sm text-ink-muted"><Icon name="shield" size={15} />Verified partner (demo)</p>}
        </div>
        <Badge tone={st.tone}>{st.label}</Badge>
      </div>
      <dl className="grid gap-1 text-[0.9375rem] sm:grid-cols-[7rem_1fr]">
        <dt className="text-ink-muted">Why</dt><dd>{r.purpose}</dd>
        <dt className="text-ink-muted">For how long</dt><dd>{r.duration_days} days{r.access_expires_at ? `, until ${r.access_expires_at.slice(0, 10)}` : ""}</dd>
        {r.status !== "pending" && <><dt className="text-ink-muted">Shared</dt><dd>{(r.approved_scope ?? []).map((s) => s.label).join("; ") || "Nothing"}</dd></>}
      </dl>
      {r.status === "pending" && (
        <fieldset className="rounded-xl border border-line bg-ivory p-3">
          <legend className="px-1 text-[0.9375rem] font-bold text-ink">What they can see (untick anything you do not want to share)</legend>
          {r.scope.map((s) => (
            <label key={s.item} className="flex min-h-11 items-center gap-3 text-[0.9375rem]">
              <input type="checkbox" checked={scope.includes(s.item)}
                onChange={(e) => setScope(e.target.checked ? [...scope, s.item] : scope.filter((x) => x !== s.item))} />
              {s.label}
            </label>
          ))}
          <p className="mt-1 text-sm text-ink-muted">Answer by {r.respond_by.slice(0, 10)}. Nothing is shared unless you approve.</p>
          {scope.length === 0 && <p className="mt-1 text-sm font-semibold text-amber-800">Choose at least one item to approve, or decline the request.</p>}
          <div className="mt-3 flex flex-wrap gap-2">
            <Button variant="cta" disabled={busy || scope.length === 0} onClick={() => act("approve", { scope_items: scope }, `Shared with ${name}.`)}>Approve and share</Button>
            <Button variant="secondary" disabled={busy} onClick={() => act("decline", {}, `Declined. ${name} sees nothing.`)}>Decline</Button>
          </div>
        </fieldset>
      )}
      {r.status === "approved" && (
        <div>
          {!confirmStop ? (
            <Button variant="danger" disabled={busy} onClick={() => setConfirmStop(true)}>Stop sharing</Button>
          ) : (
            <div role="group" aria-label="Confirm stop sharing" className="rounded-xl border border-red-200 bg-red-50 p-3">
              <p className="font-bold text-red-800">Stop sharing with {name}?</p>
              <p className="text-sm text-red-800">They lose access to future views. Copies they already downloaded cannot be recalled.</p>
              <div className="mt-2 flex flex-wrap gap-2">
                <Button variant="danger" disabled={busy} onClick={() => act("revoke", {}, `Access stopped for ${name}.`)}>Yes, stop sharing</Button>
                <Button variant="secondary" disabled={busy} onClick={() => setConfirmStop(false)}>Keep sharing</Button>
              </div>
            </div>
          )}
          <p className="mt-1 text-sm text-ink-muted">{r.revocation_note}</p>
        </div>
      )}
      {done && <p role="status" className="flex items-center gap-1.5 font-semibold text-success"><Icon name="check" size={18} />{done}</p>}
      <ErrorBox error={error} />
    </li>
  );
}

function ProgressPage() {
  const reqs = useApi<AccessRequest[]>("/consent/requests");
  const list = reqs.data ?? [];
  const pending = list.filter((r) => r.status === "pending");
  const sorted = [...pending, ...list.filter((r) => r.status !== "pending")];
  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-12 lg:gap-8">
      <div className="flex min-w-0 flex-col gap-6 lg:col-span-6">
        <FinancialProgressCard />
        <details className="group rounded-2xl border border-line bg-paper">
          <summary className="flex min-h-14 items-center gap-3 px-4"><Icon name="info" size={19} className="text-teal-ink" /><span className="flex-1 font-bold text-ink">How is this worked out?</span><Icon name="chevronDown" size={18} className="text-ink-muted transition-transform duration-150 group-open:rotate-180" /></summary>
          <div className="flex max-w-[65ch] flex-col gap-2 border-t border-line p-4 text-[0.9375rem] text-ink">
            <p>We look at your recorded history: how many months have records, money coming in and going out, bills paid on time, and how long your activity has continued.</p>
            <p>Records confirmed by a partner or paid in Inclusion count with more certainty than records you typed or photographed yourself. Missing months are treated as unknown, never as zero.</p>
            <p>Points, missions and rewards never change it. It is not a loan decision.</p>
            <p>Your detailed report shows every number and how it was calculated.</p>
          </div>
        </details>
        <Section title="Your information">
          <p className="mb-2 text-[0.9375rem] text-ink-muted">Everything about your history stays yours. Open the details when you need them.</p>
          <RecordsList only={["history", "reviews", "report", "passport"]} />
        </Section>
      </div>
      <div className="flex min-w-0 flex-col gap-3 lg:col-span-6">
        <Section title="Partner requests" action={pending.length > 0 ? <Badge tone="amber">{pending.length} waiting</Badge> : undefined}>
          <p className="mb-3 flex items-start gap-2 text-[0.9375rem] text-ink-muted"><Icon name="lock" size={18} className="mt-0.5 text-teal-ink" />A partner sees your report only if you approve, for the purpose, items and time you accept. You can stop sharing at any time.</p>
          <ErrorBox error={reqs.error} onRetry={reqs.reload} />
          {reqs.loading && !reqs.data && <Loading label="Loading requests" />}
          {reqs.data && list.length === 0 && (
            <EmptyState icon="shield" title="No partner has asked for your report">When a partner asks, the request appears here and on your home screen. You decide what they can see.</EmptyState>
          )}
          {sorted.length > 0 && <ul className="divide-y divide-line rounded-2xl border border-line bg-paper">{sorted.map((r) => <RequestPanel key={r.id} r={r} onChange={reqs.reload} />)}</ul>}
        </Section>
      </div>
    </div>
  );
}

export default function FinancialProgressPage() {
  return <Shell role="merchant" active="/merchant" back={{ href: "/merchant", label: "Home" }} title="Financial progress" intro="How your financial history is growing, and who can see it.">{() => <ProgressPage />}</Shell>;
}
