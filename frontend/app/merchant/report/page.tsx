"use client";

// "My detailed report": the unchanged Phase 1 analytical view, reached deliberately from
// Financial progress or Profile. It is the user's own data; it is just not the default screen.

import Link from "next/link";
import { useState } from "react";
import { AnalyticsView } from "@/components/Assessment";
import { Shell } from "@/components/Shell";
import { Button, Card, ErrorBox, Field, Notice, inputCls, useApi } from "@/components/ui";
import type { Analytics } from "@/lib/api";

function DetailedReport() {
  const [range, setRange] = useState({ from: "", to: "" });
  const [query, setQuery] = useState("/analytics");
  const { data, error, loading } = useApi<Analytics>(query);

  return (
    <div className="flex flex-col gap-4">
      <Notice tone="gray">
        This is your <b>detailed report</b>: the full technical view of your recorded history, including the prototype
        complementary score and evidence details. You do not need it for everyday use — your{" "}
        <Link className="underline" href="/merchant/progress">Financial progress</Link> page shows the essentials in plain
        language. Points, missions and rewards never change these numbers.
      </Notice>
      <Card title="Report period" actions={<Link className="inline-flex min-h-9 items-center text-sm font-semibold text-blue-700 underline" href="/merchant/passport">Snapshots, download and sharing</Link>}>
        <div className="flex flex-wrap items-end gap-3">
          <Field label="From"><input type="date" className={inputCls} value={range.from} onChange={(e) => setRange({ ...range, from: e.target.value })} /></Field>
          <Field label="To"><input type="date" className={inputCls} value={range.to} onChange={(e) => setRange({ ...range, to: e.target.value })} /></Field>
          <Button variant="secondary" onClick={() => setQuery(range.from && range.to ? `/analytics?from=${range.from}&to=${range.to}` : "/analytics")}>Apply</Button>
          <span className="text-xs text-slate-500">Default: the last 12 complete calendar months.</span>
        </div>
      </Card>
      <ErrorBox error={error} />
      {loading && <p className="text-sm text-slate-500">Computing indicators…</p>}
      {data && data.score.status === "no_data" && (
        <Notice tone="amber">
          No accepted records yet, so there is nothing to assess (this is <b>missing information, not a poor result</b>).
          Add records on <Link className="underline" href="/merchant/sources">Uploads &amp; sources</Link>.
        </Notice>
      )}
      {data && <AnalyticsView a={data} />}
    </div>
  );
}

export default function DetailedReportPage() {
  return <Shell role="merchant" active="/merchant/progress" title="My detailed report" intro="The full technical view of your assessment. Only you can open it here.">{() => <DetailedReport />}</Shell>;
}
