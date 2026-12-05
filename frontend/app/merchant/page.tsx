"use client";

import Link from "next/link";
import { useState } from "react";
import { AnalyticsView } from "@/components/Assessment";
import { Shell } from "@/components/Shell";
import { Button, Card, ErrorBox, Field, Notice, inputCls, useApi } from "@/components/ui";
import type { Analytics } from "@/lib/api";

function Dashboard() {
  const [range, setRange] = useState({ from: "", to: "" });
  const [query, setQuery] = useState("/analytics");
  const { data, error, loading } = useApi<Analytics>(query);

  return (
    <div className="flex flex-col gap-4">
      <Card title="Assessment period" actions={<Link className="text-sm text-blue-700 underline" href="/merchant/sources">Add evidence →</Link>}>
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
          Your passport is empty: no accepted evidence yet, so the score is <b>unavailable (not zero)</b>. Connect the
          simulated courier, upload supplier records or scanned invoices on <Link className="underline" href="/merchant/sources">Sources &amp; imports</Link>.
        </Notice>
      )}
      {data && <AnalyticsView a={data} />}
    </div>
  );
}

export default function MerchantPage() {
  return <Shell role="merchant" active="/merchant">{() => <Dashboard />}</Shell>;
}
