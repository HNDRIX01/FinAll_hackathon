"use client";

// Partner portal: request a named applicant's assessment for a stated purpose, then read ONLY the
// consented, scoped report while access is active. There is no applicant directory to browse.

import { useState } from "react";
import { PartnerReportView, type PartnerReport } from "@/components/PartnerReport";
import { Shell } from "@/components/Shell";
import { Badge, Button, Card, ErrorBox, Field, Notice, inputCls, useApi } from "@/components/ui";
import { api, openReport, type AccessRequest, type Grant, type ScopeItem } from "@/lib/api";

type PartnerMe = { id: number; name: string; kind: string; verified: boolean; scope_items: ScopeItem[]; max_duration_days: number };
type SharedItem = { grant: Grant & { scope: string }; state: string; merchant_ref: string; snapshot?: { id: number; version: number }; merchant_display_name?: string };

function RequestForm({ me, onCreated }: { me: PartnerMe; onCreated: () => void }) {
  const [ref, setRef] = useState("MRC-A-1001");
  const [purpose, setPurpose] = useState("Working-capital microloan pre-assessment");
  const [scope, setScope] = useState<string[]>(me.scope_items.map((s) => s.item));
  const [days, setDays] = useState("30");
  const [error, setError] = useState<string | null>(null);
  async function submit() {
    setError(null);
    try {
      await api("/institution/access-requests", { method: "POST", json: { merchant_ref: ref, purpose, scope_items: scope, duration_days: Number(days) } });
      onCreated();
    } catch (e) { setError((e as Error).message); }
  }
  return (
    <Card title="Request an applicant's assessment">
      {!me.verified && <Notice tone="red">Your institution is not verified in this demo: requests are refused.</Notice>}
      <div className="flex flex-col gap-3">
        <Field label="Applicant reference" hint="Exact reference given to you by the applicant (no directory search)">
          <input className={`${inputCls} font-mono`} value={ref} onChange={(e) => setRef(e.target.value)} />
        </Field>
        <Field label="Financing purpose"><input className={inputCls} value={purpose} onChange={(e) => setPurpose(e.target.value)} /></Field>
        <fieldset className="flex flex-col gap-1 text-sm">
          <legend className="font-medium text-slate-700">Scope requested</legend>
          {me.scope_items.map((s) => (
            <label key={s.item} className="flex items-center gap-2">
              <input type="checkbox" checked={scope.includes(s.item)} onChange={(e) => setScope(e.target.checked ? [...scope, s.item] : scope.filter((x) => x !== s.item))} />
              {s.label}
            </label>
          ))}
        </fieldset>
        <Field label={`Access duration (days, max ${me.max_duration_days})`}><input className={`${inputCls} w-24`} value={days} onChange={(e) => setDays(e.target.value.replace(/\D/g, ""))} /></Field>
        <ErrorBox error={error} />
        <Button disabled={!ref || purpose.trim().length < 10 || scope.length === 0 || !Number(days)} onClick={submit}>Send request</Button>
      </div>
    </Card>
  );
}

function Portal() {
  const me = useApi<PartnerMe>("/institution/me");
  const reqs = useApi<AccessRequest[]>("/institution/access-requests");
  const shared = useApi<SharedItem[]>("/institution/passports");
  const [report, setReport] = useState<{ title: string; r: PartnerReport; html: string } | null>(null);
  const [err, setErr] = useState<string | null>(null);

  async function openRequest(r: AccessRequest) {
    setErr(null);
    try {
      const out = await api<{ report: PartnerReport }>(`/institution/access-requests/${r.id}/report`);
      setReport({ title: `Request #${r.id}`, r: out.report, html: `/institution/access-requests/${r.id}/report.html` });
    } catch (e) { setReport(null); setErr((e as Error).message); reqs.reload(); }
  }
  async function openShared(snapshotId: number) {
    setErr(null);
    try {
      const out = await api<{ report: PartnerReport }>(`/institution/passports/${snapshotId}`);
      setReport({ title: `Shared snapshot ${snapshotId}`, r: out.report, html: `/institution/passports/${snapshotId}/report.html` });
    } catch (e) { setReport(null); setErr((e as Error).message); shared.reload(); }
  }

  return (
    <div className="flex flex-col gap-4">
      <Notice tone="gray">Reports are available only after the applicant explicitly approves, only for the approved items and only until expiry or revocation. Every read and export is audited. Your institution keeps its own financing decision.</Notice>
      <div className="grid gap-4 lg:grid-cols-2">
        {me.data && <RequestForm me={me.data} onCreated={reqs.reload} />}
        <Card title="My requests" actions={<Button variant="secondary" onClick={() => { reqs.reload(); shared.reload(); }}>Refresh</Button>}>
          <ErrorBox error={reqs.error ?? err} />
          <ul className="flex flex-col gap-2 text-sm">
            {(reqs.data ?? []).map((r) => (
              <li key={r.id} className="rounded border border-slate-200 p-2">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono">{r.applicant_ref}</span>
                  <Badge tone={r.status === "approved" ? "green" : r.status === "pending" ? "amber" : "gray"}>{r.status}</Badge>
                </div>
                <p className="text-xs text-slate-600">{r.purpose} · requested {r.scope.map((s) => s.item).join(", ")}</p>
                {r.approved_scope && <p className="text-xs text-slate-600">Approved: {r.approved_scope.map((s) => s.item).join(", ")}</p>}
                {r.report_available && <div className="mt-1"><Button variant="secondary" onClick={() => openRequest(r)}>Open report</Button></div>}
              </li>
            ))}
            {reqs.data?.length === 0 && <li className="text-slate-500">No requests yet.</li>}
          </ul>
          {(shared.data ?? []).length > 0 && (
            <>
              <h3 className="mt-4 text-sm font-semibold">Shared on the applicant&apos;s own initiative</h3>
              <ul className="mt-1 flex flex-col gap-1 text-sm">
                {(shared.data ?? []).map((s) => (
                  <li key={s.grant.id} className="flex items-center justify-between gap-2">
                    <span>{s.merchant_display_name ?? s.merchant_ref} · {s.grant.purpose}</span>
                    <span className="flex items-center gap-2"><Badge tone={s.state === "active" ? "green" : "gray"}>{s.state}</Badge>
                      {s.state === "active" && <Button variant="secondary" onClick={() => openShared(s.grant.snapshot_id)}>View</Button>}</span>
                  </li>
                ))}
              </ul>
            </>
          )}
        </Card>
      </div>
      {report && (
        <Card title={report.title} actions={<Button variant="secondary" onClick={() => openReport(report.html).catch((e: Error) => setErr(e.message))}>Printable report</Button>}>
          <PartnerReportView r={report.r} />
        </Card>
      )}
    </div>
  );
}

export default function InstitutionPage() {
  return <Shell role="institution" active="/institution" title="Access requests and reports" intro="Ask an applicant for their report. You see it only after they approve.">{() => <Portal />}</Shell>;
}
