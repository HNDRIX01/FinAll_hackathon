"use client";

import { useState } from "react";
import { AnalyticsView } from "@/components/Assessment";
import { Shell } from "@/components/Shell";
import { Badge, Button, Card, ErrorBox, Notice, useApi } from "@/components/ui";
import { api, openReport, type Grant, type Snapshot, type SnapshotSummary } from "@/lib/api";
import { STATUS_LABELS } from "@/lib/format";

type Item = { grant: Grant; state: string; merchant_ref: string; snapshot?: SnapshotSummary; merchant_display_name?: string };
type Detail = Snapshot & { grant: Grant; notice: string };

function Portal() {
  const { data, error, reload } = useApi<Item[]>("/institution/passports");
  const [detail, setDetail] = useState<Detail | null>(null);
  const [err, setErr] = useState<string | null>(null);

  async function open(snapshotId: number) {
    setErr(null);
    try {
      setDetail(await api<Detail>(`/institution/passports/${snapshotId}`));
    } catch (e) {
      setDetail(null);
      setErr((e as Error).message);
      reload();
    }
  }
  return (
    <div className="flex flex-col gap-4">
      <Card title="Passports shared with your institution" actions={<Button variant="secondary" onClick={reload}>Refresh</Button>}>
        <Notice tone="gray">You only see snapshots a merchant explicitly shared with you, for the stated purpose, until expiry or revocation. Every access is audited. The score is supplementary: your institution keeps its own financing decision.</Notice>
        <ErrorBox error={error ?? err} />
        <table className="mt-3 w-full text-sm">
          <thead className="text-left text-xs text-slate-500"><tr><th className="py-1">Merchant</th><th>Purpose</th><th>Expires</th><th>Grant</th><th>Assessment</th><th /></tr></thead>
          <tbody>
            {(data ?? []).map((it) => (
              <tr key={it.grant.id} className="border-t border-slate-100">
                <td className="py-1">{it.merchant_display_name ?? <span className="text-slate-500">hidden</span>}<div className="font-mono text-xs text-slate-500">{it.merchant_ref}</div></td>
                <td className="text-xs">{it.grant.purpose}</td>
                <td className="text-xs">{it.grant.expires_at.slice(0, 10)}</td>
                <td><Badge tone={it.state === "active" ? "green" : "gray"}>{it.state}</Badge></td>
                <td className="text-xs">{it.snapshot ? `v${it.snapshot.version} · ${STATUS_LABELS[it.snapshot.score_status] ?? it.snapshot.score_status} · score ${it.snapshot.score ?? "—"}` : "access ended"}</td>
                <td>{it.state === "active" && <Button variant="secondary" onClick={() => open(it.grant.snapshot_id)}>View</Button>}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {data?.length === 0 && <p className="mt-2 text-sm text-slate-500">No passport has been shared with you.</p>}
      </Card>
      {detail && (
        <Card title={`${detail.payload.merchant?.display_name} (${detail.payload.merchant?.merchant_ref}) · snapshot v${detail.version}`}
          actions={<Button variant="secondary" onClick={() => openReport(`/institution/passports/${detail.id}/report.html`).catch((e: Error) => setErr(e.message))}>Printable report</Button>}>
          <Notice tone="blue">{detail.notice}</Notice>
          <p className="mt-2 font-mono text-xs text-slate-500">SHA-256 {detail.payload_sha256} · generated {detail.generated_at} · sector {detail.payload.merchant?.sector}</p>
          {detail.payload.labels?.contains_simulated_data && <div className="mt-2"><Notice tone="amber">{detail.payload.labels.simulated_sources}</Notice></div>}
          <div className="mt-3"><AnalyticsView a={detail.payload.analytics} /></div>
          <div className="mt-4 grid gap-4 lg:grid-cols-2">
            <Card title="Open review flags">
              <ul className="text-sm">
                {(detail.payload.review_status?.open_flags ?? []).map((f: { id: number; rule_code: string; severity: string; explanation: string }) => <li key={f.id}>{f.rule_code} ({f.severity}): {f.explanation}</li>)}
                {(detail.payload.review_status?.open_flags ?? []).length === 0 && <li className="text-slate-500">None</li>}
              </ul>
            </Card>
            <Card title="Limitations">
              <ul className="list-disc pl-5 text-sm">{(detail.payload.limitations ?? []).map((l: string) => <li key={l}>{l}</li>)}</ul>
            </Card>
          </div>
        </Card>
      )}
    </div>
  );
}

export default function InstitutionPage() {
  return <Shell role="institution" active="/institution">{() => <Portal />}</Shell>;
}
