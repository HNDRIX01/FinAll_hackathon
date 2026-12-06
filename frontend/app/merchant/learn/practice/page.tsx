"use client";

// Practice (Phase 3 Learn): every lesson, as often as wanted, graded by the server. No points, no reward, no
// effect on the daily challenge.

import { useEffect, useState } from "react";
import { Icon } from "@/components/Icon";
import { LearnQuestion, type Graded, type LText, type PublicLesson } from "@/components/LearnQuestion";
import { LocaleFrame } from "@/components/Locale";
import { Shell } from "@/components/Shell";
import { Button, ErrorBox, Loading, useApi } from "@/components/ui";
import { api } from "@/lib/api";
import { pick, t, type Locale } from "@/lib/i18n";

type Item = { code: string; day: number; topic: string; question: LText };

function Practice({ locale }: { locale: Locale }) {
  const list = useApi<Item[]>("/learn/practice");
  const [code, setCode] = useState<string | null>(null);
  const [lesson, setLesson] = useState<PublicLesson | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    if (!code) return;
    let cancelled = false;
    api<PublicLesson>(`/learn/practice/${code}`).then((l) => { if (!cancelled) setLesson(l); }).catch(() => { if (!cancelled) setError("err.generic"); });
    return () => { cancelled = true; };
  }, [code]);
  const answer = (option: string) => api<Graded>(`/learn/practice/${code}/answer`, { method: "POST", json: { option_id: option } });

  if (list.error || error) return <ErrorBox error={t(locale, "err.generic")} onRetry={() => { setError(null); list.reload(); }} />;
  if (!list.data) return <Loading />;
  if (code) {
    const i = list.data.findIndex((x) => x.code === code);
    const next = list.data[(i + 1) % list.data.length];
    return (
      <div className="flex flex-col gap-4">
        <Button variant="quiet" onClick={() => { setCode(null); setLesson(null); }}>
          <Icon name={locale === "ar-TN" ? "chevronRight" : "chevronLeft"} size={18} />{t(locale, "learn.list")}
        </Button>
        {lesson?.code === code ? (
          <LearnQuestion key={code} lesson={lesson} locale={locale} onAnswer={answer}
            label={`${t(locale, "learn.practice_title")} · ${lesson.day}/30`}
            after={() => (
              <div className="mt-2 flex flex-col items-start gap-2">
                <p className="text-sm text-ink-muted">{t(locale, "learn.practice_note")}</p>
                <Button variant="primary" onClick={() => { setLesson(null); setCode(next.code); }}>{t(locale, "learn.next")}</Button>
              </div>
            )} />
        ) : <Loading />}
      </div>
    );
  }
  return (
    <section aria-labelledby="pick-title">
      <h2 id="pick-title" className="mb-2 text-lg font-bold text-navy">{t(locale, "learn.pick")}</h2>
      <ol className="divide-y divide-line overflow-hidden rounded-2xl border border-line bg-paper">
        {list.data.map((x) => (
          <li key={x.code}>
            <button type="button" onClick={() => setCode(x.code)} className="flex min-h-14 w-full items-center gap-3 px-4 py-2 text-start hover:bg-[#f5f2e2]">
              <span className="amount grid h-9 w-9 shrink-0 place-items-center rounded-full bg-emerald-50 font-bold text-teal-ink">{x.day}</span>
              <span className="min-w-0 flex-1 text-[0.9375rem] text-ink" dir="auto">{pick(x.question, locale)}</span>
              <Icon name={locale === "ar-TN" ? "chevronLeft" : "chevronRight"} size={18} className="text-ink-muted" />
            </button>
          </li>
        ))}
      </ol>
    </section>
  );
}

export default function PracticePage() {
  return (
    <Shell role="merchant" active="/merchant/missions" back={{ href: "/merchant/learn", label: "Learn" }}>
      {() => (
        <div className="max-w-3xl">
          <LocaleFrame>
            {(locale) => (
              <>
                <div>
                  <h1 className="text-[1.75rem] font-extrabold leading-tight text-navy sm:text-[2rem]">{t(locale, "learn.practice_title")}</h1>
                  <p className="mt-1 text-base text-ink-muted">{t(locale, "learn.practice_intro")}</p>
                </div>
                <Practice locale={locale} />
              </>
            )}
          </LocaleFrame>
        </div>
      )}
    </Shell>
  );
}
