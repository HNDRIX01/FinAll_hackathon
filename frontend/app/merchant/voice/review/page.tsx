"use client";

// Check what was heard (Phase 3 voice). /merchant/voice/review#<draft id>; without an id it lists recordings
// that still have activities to check.

import Link from "next/link";
import { useEffect, useState } from "react";
import { Icon } from "@/components/Icon";
import { LocaleFrame } from "@/components/Locale";
import { Shell } from "@/components/Shell";
import { ButtonLink, EmptyState, ErrorBox, Loading, useApi } from "@/components/ui";
import { VoiceReview, type VDraft } from "@/components/VoiceReview";
import { api } from "@/lib/api";
import { formatDate } from "@/lib/format";
import { t, type Locale } from "@/lib/i18n";
import { useHashNumber } from "@/lib/records";

function Waiting({ locale }: { locale: Locale }) {
  const { data, error, reload } = useApi<{ id: number; capture_date: string; pending: number }[]>("/voice/drafts");
  if (error) return <ErrorBox error={t(locale, "err.generic")} onRetry={reload} />;
  if (!data) return <Loading />;
  if (!data.length) {
    return <EmptyState icon="check" title={t(locale, "review.no_waiting")}
      action={<ButtonLink href="/merchant/voice" variant="primary" size="sm">{t(locale, "review.record_new")}</ButtonLink>} />;
  }
  return (
    <section aria-labelledby="w-title">
      <h2 id="w-title" className="mb-2 text-lg font-bold text-navy">{t(locale, "review.waiting")}</h2>
      <ul className="divide-y divide-line overflow-hidden rounded-2xl border border-line bg-paper">
        {data.map((d) => (
          <li key={d.id}><a href={`#${d.id}`} className="flex min-h-14 items-center gap-3 px-4 no-underline hover:bg-[#f5f2e2]">
            <Icon name="history" size={19} className="text-teal-ink" />
            <span className="flex-1 font-semibold text-ink">{formatDate(d.capture_date)} · {d.pending}</span>
            <Icon name={locale === "ar-TN" ? "chevronLeft" : "chevronRight"} size={18} className="text-ink-muted" />
          </a></li>
        ))}
      </ul>
    </section>
  );
}

function Draft({ id, locale }: { id: number; locale: Locale }) {
  const [draft, setDraft] = useState<VDraft | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [tick, setTick] = useState(0);
  useEffect(() => {
    let cancelled = false;
    api<VDraft>(`/voice/drafts/${id}`).then((d) => { if (!cancelled) { setDraft(d); setError(null); } })
      .catch(() => { if (!cancelled) setError("err.generic"); });
    return () => { cancelled = true; };
  }, [id, tick]);
  if (error) return <ErrorBox error={t(locale, error)} onRetry={() => setTick((n) => n + 1)} />;
  if (!draft) return <Loading />;
  if (draft.status === "cancelled") {
    return <EmptyState icon="info" title={t(locale, "voice.cancelled")}
      action={<ButtonLink href="/merchant/voice" variant="primary" size="sm">{t(locale, "review.record_new")}</ButtonLink>} />;
  }
  return <VoiceReview key={draft.id} initial={draft} locale={locale} />;
}

function Page({ locale }: { locale: Locale }) {
  const id = useHashNumber();
  if (id === undefined) return <Loading />;
  return id ? <Draft id={id} locale={locale} /> : <Waiting locale={locale} />;
}

export default function VoiceReviewPage() {
  return (
    <Shell role="merchant" active="/merchant/records" back={{ href: "/merchant/voice", label: "Record" }}>
      {() => (
        <div className="max-w-3xl">
          <LocaleFrame>
            {(locale) => (
              <>
                <div>
                  <h1 className="text-[1.75rem] font-extrabold leading-tight text-navy sm:text-[2rem]">{t(locale, "review.title")}</h1>
                  <p className="mt-1 text-base text-ink-muted">{t(locale, "review.intro")}</p>
                </div>
                <Page locale={locale} />
                <p className="text-sm"><Link href="/merchant/records" className="font-bold text-teal-ink">{t(locale, "back_history")}</Link></p>
              </>
            )}
          </LocaleFrame>
        </div>
      )}
    </Shell>
  );
}
