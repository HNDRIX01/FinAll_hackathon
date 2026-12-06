"use client";

// Learn (Phase 3, D45): the 30-day challenge. One daily lesson and question, graded by the server; 10 points per
// credited day, badges at 7/14/21, a one-time 5 DT simulated sponsor reward at 30 distinct days. Practice and the
// three earlier lessons are secondary. French and Tunisian Arabic (RTL) for the challenge; the earlier lessons
// are English.

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { Icon } from "@/components/Icon";
import { LearnQuestion, type Graded, type LText, type PublicLesson } from "@/components/LearnQuestion";
import { LocaleFrame } from "@/components/Locale";
import { Shell } from "@/components/Shell";
import { Badge, Button, ErrorBox, Loading, Notice, Points, useApi } from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import { t, type Locale } from "@/lib/i18n";
import { useHash } from "@/lib/records";

type Reward = { status: string; cash_millimes: number } | null;
type Today = {
  enrolled: boolean; state: "not_enrolled" | "ready" | "done_today" | "finished"; completed_days: number; total_days: number;
  lesson?: PublicLesson | null; milestones?: { days: number; reached: boolean }[]; xp_total?: number; reward?: Reward;
  terms: { total_days: number; xp_per_day: number; reward_millimes: number; running: boolean; funding_available: boolean };
};
type AnswerOut = Today & { correct: boolean | null; explanation: LText | null; hint: LText | null; xp_awarded: number;
  milestone?: number | null; already_done_today?: boolean };

type Lesson = {
  code: string; title: string; minutes: number; body: string[]; quiz: { q: string; options: string[] }[];
  completed: boolean; reward_points: number; score_effect: string;
};
type QuizResult = { passed: boolean; correct: number; total: number; wrong_questions: number[]; message: string; points_awarded: number };

function LessonPanel({ l, onDone, focused = false }: { l: Lesson; onDone: () => void; focused?: boolean }) {
  const [answers, setAnswers] = useState<(number | null)[]>(l.quiz.map(() => null));
  const [result, setResult] = useState<QuizResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [missing, setMissing] = useState(false);
  const resultRef = useRef<HTMLDivElement>(null);
  useEffect(() => { if (result) resultRef.current?.focus(); }, [result]);
  async function submit() {
    if (answers.some((a) => a === null)) { setMissing(true); return; }
    setMissing(false); setError(null);
    try {
      const r = await api<QuizResult>(`/learn/lessons/${l.code}/complete`, { method: "POST", json: { answers } });
      setResult(r);
      if (r.passed) onDone();
    } catch (e) { setError((e as Error).message); }
  }
  return (
    <details id={l.code} className="group scroll-mt-20 rounded-2xl border border-line bg-paper" open={focused}>
      <summary className="flex min-h-16 items-center gap-3 p-4 sm:p-5">
        <span className={`grid h-10 w-10 shrink-0 place-items-center rounded-full ${l.completed ? "bg-success-soft text-success" : "bg-emerald-50 text-teal-ink"}`}>
          <Icon name={l.completed ? "check" : "book"} size={20} />
        </span>
        <span className="min-w-0 flex-1">
          <span className="block text-[1.0625rem] font-bold text-navy">{l.title}</span>
          <span className="flex flex-wrap items-center gap-x-2 text-sm text-ink-muted">{l.minutes} minutes · {l.completed ? "Done" : <>earn <Points value={l.reward_points} className="text-sm" /></>}</span>
        </span>
        <Icon name="chevronDown" size={20} className="text-ink-muted transition-transform duration-150 group-open:rotate-180" />
      </summary>
      <div className="border-t border-line px-4 pb-5 pt-4 sm:px-5">
        <div className="flex max-w-[65ch] flex-col gap-2 text-base text-ink">{l.body.map((p) => <p key={p}>{p}</p>)}</div>
        <form noValidate onSubmit={(e) => { e.preventDefault(); submit(); }} className="mt-4 flex flex-col gap-4">
          <ol className="flex flex-col gap-4">
            {l.quiz.map((q, qi) => {
              const wrong = result?.wrong_questions.includes(qi);
              return (
                <li key={q.q}>
                  <fieldset>
                    <legend className={`font-bold ${wrong ? "text-red-700" : "text-ink"}`}>{qi + 1}. {q.q}{wrong && <span className="ml-1 text-sm font-semibold">(try again)</span>}</legend>
                    <div className="mt-1 flex flex-col gap-1">
                      {q.options.map((o, oi) => (
                        <label key={o} className={`flex min-h-11 items-center gap-3 rounded-xl border px-3 text-[0.9375rem] ${answers[qi] === oi ? "border-navy bg-ivory" : "border-line"}`}>
                          <input type="radio" name={`${l.code}-${qi}`} checked={answers[qi] === oi}
                            onChange={() => { setAnswers(answers.map((a, i) => (i === qi ? oi : a))); setMissing(false); }} />
                          {o}
                        </label>
                      ))}
                    </div>
                  </fieldset>
                </li>
              );
            })}
          </ol>
          {missing && <p role="alert" className="flex items-center gap-1.5 font-semibold text-red-700"><Icon name="alert" size={16} />Answer every question, then check again.</p>}
          <Button type="submit" variant="primary" className="self-start">Check my answers</Button>
          {result && (
            <div ref={resultRef} tabIndex={-1} className="focus:outline-none">
              <Notice tone={result.passed ? "green" : "amber"}>
                <span className="font-bold">{result.correct} of {result.total} correct.</span> {result.message}
                {result.points_awarded > 0 && <> You earned <Points value={result.points_awarded} />.</>}
              </Notice>
            </div>
          )}
          <ErrorBox error={error} />
        </form>
        <p className="mt-3 text-sm text-ink-muted">{l.score_effect}</p>
      </div>
    </details>
  );
}

function OtherLessons({ locale }: { locale: Locale }) {
  const { data, error, loading, reload } = useApi<Lesson[]>("/learn/lessons");
  const done = (data ?? []).filter((l) => l.completed).length;
  const hash = useHash();
  const wanted = !!hash && (data ?? []).some((l) => l.code === hash);
  useEffect(() => {
    if (wanted) document.getElementById(hash!)?.scrollIntoView({ block: "start" });
  }, [wanted, hash]);
  return (
    <details className="group/other rounded-2xl border border-line bg-paper" open={wanted}>
      <summary className="flex min-h-14 items-center gap-3 px-4"><Icon name="book" size={19} className="text-teal-ink" />
        <span className="flex-1 font-bold text-ink">{t(locale, "learn.other")}</span>
        {data && <Badge tone={done === data.length ? "green" : "teal"} icon={null}>{done}/{data.length}</Badge>}
        <Icon name="chevronDown" size={18} className="text-ink-muted transition-transform duration-150 group-open/other:rotate-180" />
      </summary>
      <div dir="ltr" lang="en" className="flex flex-col gap-3 border-t border-line p-3 sm:p-4">
        <ErrorBox error={error} onRetry={reload} />
        {loading && !data && <Loading label="Loading lessons" />}
        {(data ?? []).map((l) => <LessonPanel key={l.code} l={l} onDone={reload} focused={l.code === hash} />)}
      </div>
    </details>
  );
}

function rewardText(locale: Locale, r: Reward): string | null {
  if (!r) return null;
  return t(locale, r.status === "issued" ? "learn.reward_issued" : r.status === "unfunded" ? "learn.reward_unfunded" : "learn.reward_pending");
}

function ProgressHeader({ s, locale }: { s: Today; locale: Locale }) {
  const pct = Math.round((s.completed_days / s.total_days) * 100);
  const showDay = s.state === "ready" ? s.completed_days + 1 : s.completed_days;
  return (
    <section aria-labelledby="lp-title" className="rounded-2xl border border-emerald-200 bg-emerald-50/70 p-4 sm:p-5">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 id="lp-title" className="text-lg font-bold text-navy">{t(locale, "learn.day", { n: showDay, total: s.total_days })}</h2>
        {typeof s.xp_total === "number" && <Points value={s.xp_total} />}
      </div>
      <div role="progressbar" aria-valuemin={0} aria-valuemax={s.total_days} aria-valuenow={s.completed_days}
        aria-label={t(locale, "learn.day", { n: s.completed_days, total: s.total_days })} className="mt-2 h-2.5 w-full overflow-hidden rounded-full bg-slate-200">
        <div className="h-full rounded-full bg-slate-teal" style={{ width: `${pct}%` }} />
      </div>
      <ul className="mt-3 flex flex-wrap gap-2" aria-label={t(locale, "learn.badges")}>
        {(s.milestones ?? []).map((m) => (
          <li key={m.days} className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-sm font-semibold ${m.reached ? "bg-navy text-ivory" : "border border-slate-300 text-ink-muted"}`}>
            <Icon name={m.reached ? (m.days === 30 ? "gift" : "star") : "lock"} size={14} strokeWidth={2.2} />
            <span className="amount">{m.days}</span><span className="sr-only">{m.reached ? " ✓" : ""}</span>
          </li>
        ))}
      </ul>
    </section>
  );
}

function Daily({ locale }: { locale: Locale }) {
  const [s, setS] = useState<Today | null>(null);
  const [current, setCurrent] = useState<PublicLesson | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [tick, setTick] = useState(0);
  const last = useRef<AnswerOut | null>(null);
  useEffect(() => {
    let cancelled = false;
    api<Today>("/learn/today").then((d) => { if (!cancelled) { setS(d); setCurrent(d.lesson ?? null); setError(null); } })
      .catch(() => { if (!cancelled) setError("err.generic"); });
    return () => { cancelled = true; };
  }, [tick]);

  async function enroll() {
    setBusy(true);
    try { const d = await api<Today>("/learn/enroll", { method: "POST" }); setS(d); setCurrent(d.lesson ?? null); }
    catch (e) { setError(e instanceof ApiError && e.code === "campaign_inactive" ? "learn.not_running" : "err.generic"); }
    finally { setBusy(false); }
  }
  async function answer(option: string): Promise<Graded> {
    const out = await api<AnswerOut>("/learn/answer", { method: "POST", json: { lesson_code: current!.code, option_id: option, idempotency_key: crypto.randomUUID() } });
    last.current = out;
    setS(out);
    if (out.already_done_today) setCurrent(null);
    return { correct: out.correct, explanation: out.explanation, hint: out.hint };
  }

  if (error) return <ErrorBox error={t(locale, error)} onRetry={() => setTick((n) => n + 1)} />;
  if (!s) return <Loading />;
  if (!s.enrolled) {
    return (
      <section aria-labelledby="terms-title" className="rounded-[1.375rem] border border-line bg-paper p-5 sm:p-7">
        <h2 id="terms-title" className="text-xl font-bold text-navy">{t(locale, "learn.terms_title")}</h2>
        <ul className="mt-3 flex flex-col gap-2 text-base text-ink">
          {["learn.t1", "learn.t2", "learn.t3", "learn.t4", "learn.t5"].map((k, i) => (
            <li key={k} className="flex items-start gap-2"><Icon name={["clock", "repeat", "star", "gift", "shield"][i] as "clock"} size={19} className="mt-1 shrink-0 text-teal-ink" />{t(locale, k)}</li>
          ))}
        </ul>
        <p className={`mt-3 text-[0.9375rem] font-semibold ${s.terms.funding_available ? "text-success" : "text-amber-800"}`}>{t(locale, s.terms.funding_available ? "learn.funded" : "learn.unfunded")}</p>
        <div className="mt-4">
          {s.terms.running ? <Button variant="cta" size="lg" onClick={enroll} disabled={busy}>{t(locale, "learn.start")}</Button>
            : <Notice tone="amber">{t(locale, "learn.not_running")}</Notice>}
        </div>
      </section>
    );
  }
  const a = last.current;
  return (
    <div className="flex flex-col gap-4">
      <ProgressHeader s={s} locale={locale} />
      {current ? (
        <LearnQuestion key={current.code} lesson={current} locale={locale} onAnswer={answer}
          label={`${t(locale, "learn.lesson")} · ${t(locale, "learn.day", { n: current.day, total: s.total_days })}`}
          after={() => (
            <div className="mt-2 flex flex-col gap-1 text-base">
              {a && a.xp_awarded > 0 && <p className="font-bold text-teal-ink">{t(locale, "learn.points", { n: a.xp_awarded })}</p>}
              {a?.milestone && <p className="font-bold text-navy">{t(locale, "learn.milestone", { n: a.milestone })}</p>}
              {s.state === "finished" ? <p className="font-bold text-navy">{t(locale, "learn.finished")} {rewardText(locale, s.reward ?? null)}</p>
                : <p className="text-ink">{t(locale, "learn.done_today", { n: s.completed_days + 1 })}</p>}
            </div>
          )} />
      ) : s.state === "finished" ? (
        <Notice tone="green">{t(locale, "learn.finished")} {rewardText(locale, s.reward ?? null)}</Notice>
      ) : (
        <Notice tone="green">{t(locale, "learn.done_today", { n: s.completed_days + 1 })}</Notice>
      )}
    </div>
  );
}

export default function LearnPage() {
  return (
    <Shell role="merchant" active="/merchant/missions" back={{ href: "/merchant", label: "Home" }}>
      {() => (
        <div className="max-w-3xl">
          <LocaleFrame>
            {(locale) => (
              <>
                <div>
                  <h1 className="text-[1.75rem] font-extrabold leading-tight text-navy sm:text-[2rem]">{t(locale, "learn.title")}</h1>
                  <p className="mt-1 text-base text-ink-muted">{t(locale, "learn.intro")}</p>
                </div>
                <Daily locale={locale} />
                <Link href="/merchant/learn/practice" className="inline-flex min-h-11 items-center gap-2 font-bold text-teal-ink"><Icon name="book" size={18} />{t(locale, "learn.practice")}</Link>
                <OtherLessons locale={locale} />
              </>
            )}
          </LocaleFrame>
        </div>
      )}
    </Shell>
  );
}
