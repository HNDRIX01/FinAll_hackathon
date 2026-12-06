"use client";

// Check what we read (D36). /merchant/records/review#<import id>. Without an id it lists uploads that are
// waiting for confirmation, so the progress summary's "Check the amounts we read" step always lands here.

import { useEffect, useState } from "react";
import { DocumentReview, ExportReview } from "@/components/DocumentReview";
import { Icon } from "@/components/Icon";
import { Shell } from "@/components/Shell";
import { ButtonLink, EmptyState, ErrorBox, Loading, useApi } from "@/components/ui";
import { api, type ImportBatch } from "@/lib/api";
import { formatDate } from "@/lib/format";
import { DOC_TYPE_LABEL, SOURCE_KIND_LABEL, useHashNumber } from "@/lib/records";

function Waiting() {
  const { data, error, reload } = useApi<ImportBatch[]>("/imports");
  const open = (data ?? []).filter((b) => b.status === "parsed");
  if (error) return <ErrorBox error="We could not load your uploads." onRetry={reload} />;
  if (!data) return <Loading label="Loading your uploads" />;
  if (!open.length) {
    return (
      <EmptyState icon="check" title="Nothing waiting for you"
        action={<ButtonLink href="/merchant/records/add" variant="primary" size="sm"><Icon name="plus" size={16} />Add a document</ButtonLink>}>
        Every upload has been checked and saved.
      </EmptyState>
    );
  }
  return (
    <section aria-labelledby="waiting-title">
      <h2 id="waiting-title" className="mb-2 text-lg font-bold text-navy">Waiting for your check</h2>
      <ul className="divide-y divide-line overflow-hidden rounded-2xl border border-line bg-paper">
        {open.map((b) => (
          <li key={b.id}>
            <a href={`#${b.id}`} className="flex min-h-16 items-center gap-3 px-4 py-3 no-underline hover:bg-[#f5f2e2]">
              <span className="grid h-10 w-10 shrink-0 place-items-center rounded-full bg-amber-50 text-amber-800"><Icon name="file" size={19} /></span>
              <span className="min-w-0 flex-1">
                <span className="block font-bold text-ink">{b.source_kind === "document" ? DOC_TYPE_LABEL[b.header?.document_type ?? "unknown"] ?? "Document" : SOURCE_KIND_LABEL[b.source_kind] ?? "Upload"}</span>
                <span className="block text-sm text-ink-muted">Added {formatDate(b.created_at)}</span>
              </span>
              <span className="font-bold text-teal-ink">Check</span>
              <Icon name="chevronRight" size={18} className="text-ink-muted" />
            </a>
          </li>
        ))}
      </ul>
    </section>
  );
}

function Review({ id }: { id: number }) {
  const [batch, setBatch] = useState<ImportBatch | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [tick, setTick] = useState(0);
  useEffect(() => {
    let cancelled = false;
    api<ImportBatch>(`/imports/${id}?limit=300`)
      .then((b) => { if (!cancelled) { setBatch(b); setError(null); } })
      .catch((e: Error) => { if (!cancelled) setError(/not found/i.test(e.message) ? "We could not find this upload." : "We could not load this upload."); });
    return () => { cancelled = true; };
  }, [id, tick]);
  const load = () => { setError(null); setTick((t) => t + 1); };

  if (error) return <ErrorBox error={error} onRetry={load} />;
  if (!batch) return <Loading label="Loading what we read" />;
  if (batch.status === "confirmed") {
    return (
      <EmptyState icon="check" title="Already saved" action={<ButtonLink href={`/merchant/records#added-${batch.id}`} variant="primary" size="sm">See it in History</ButtonLink>}>
        You confirmed this upload{batch.confirmed_at ? ` on ${formatDate(batch.confirmed_at)}` : ""}.
      </EmptyState>
    );
  }
  if (batch.status !== "parsed") {
    const text = batch.status === "duplicate" ? "This file was already added, so it was not saved again." : batch.status === "failed" ? "We could not read this file." : "This upload was removed. Nothing was saved.";
    return (
      <EmptyState icon="info" title={text} action={<ButtonLink href="/merchant/records/add" variant="primary" size="sm"><Icon name="plus" size={16} />Add a document</ButtonLink>} />
    );
  }
  return batch.source_kind === "document"
    ? <DocumentReview key={batch.id} batch={batch} onReload={load} />
    : <ExportReview key={batch.id} batch={batch} onReload={load} />;
}

function Page() {
  const id = useHashNumber();
  if (id === undefined) return <Loading />;
  return <div className="max-w-3xl">{id ? <Review id={id} /> : <Waiting />}</div>;
}

export default function ReviewPage() {
  return (
    <Shell role="merchant" active="/merchant/records" back={{ href: "/merchant/records", label: "History" }}
      title="Check what we read" intro="Correct anything that is wrong, then confirm. Nothing is saved before you confirm.">
      {() => <Page />}
    </Shell>
  );
}
