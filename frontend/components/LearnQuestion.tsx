"use client";

// One lesson + one question (Phase 3 Learn). Three options, immediate feedback, a gentle hint and a retry after
// a wrong answer. The browser never knows the right answer: the server grades and returns the explanation.

import { useEffect, useRef, useState, type ReactNode } from "react";
import { pick, t, type Locale } from "@/lib/i18n";
import { Icon } from "./Icon";
import { Button, ErrorBox } from "./ui";

export type LText = Record<string, string>;
export type PublicLesson = { code: string; day: number; topic: string; lesson: LText; question: LText;
  options: ({ id: string } & LText)[] };
export type Graded = { correct: boolean | null; explanation: LText | null; hint: LText | null };

export function LearnQuestion({ lesson, locale, onAnswer, after, label }: {
  lesson: PublicLesson; locale: Locale; label: string;
  onAnswer: (optionId: string) => Promise<Graded>;
  /** Shown under a correct answer (points, next steps). */
  after?: (g: Graded) => ReactNode;
}) {
  const [choice, setChoice] = useState<string | null>(null);
  const [graded, setGraded] = useState<Graded | null>(null);
  const [missing, setMissing] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const feedback = useRef<HTMLDivElement>(null);
  useEffect(() => { if (graded || error || missing) feedback.current?.focus(); }, [graded, error, missing]);

  async function submit() {
    if (!choice) { setMissing(true); return; }
    setMissing(false); setBusy(true); setError(null);
    try { setGraded(await onAnswer(choice)); } catch { setError(t(locale, "err.generic")); } finally { setBusy(false); }
  }
  const done = graded?.correct === true;
  const name = `q-${lesson.code}`;

  return (
    <section aria-labelledby={`${name}-title`} className="rounded-[1.375rem] border border-line bg-paper p-5 sm:p-7">
      <p className="text-sm font-bold text-teal-ink">{label}</p>
      <p className="mt-2 rounded-xl bg-emerald-50/70 p-3 text-base text-ink">{pick(lesson.lesson, locale)}</p>
      <h2 id={`${name}-title`} className="mt-4 text-xl font-bold leading-snug text-navy">{pick(lesson.question, locale)}</h2>
      <form noValidate onSubmit={(e) => { e.preventDefault(); submit(); }} className="mt-4 flex flex-col gap-3">
        <fieldset disabled={done || busy} className="flex flex-col gap-2">
          <legend className="sr-only">{pick(lesson.question, locale)}</legend>
          {lesson.options.map((o) => {
            const picked = choice === o.id;
            const wrongPick = graded?.correct === false && picked;
            return (
              <label key={o.id} className={`flex min-h-14 cursor-pointer items-center gap-3 rounded-xl border-2 px-4 text-base font-semibold transition-colors duration-150 ${done && picked ? "border-success bg-success-soft text-success" : wrongPick ? "border-amber-500 bg-amber-50 text-ink" : picked ? "border-navy bg-[#eef1f7] text-navy" : "border-slate-300 text-ink hover:border-slate-400"}`}>
                <input type="radio" name={name} value={o.id} checked={picked} onChange={() => { setChoice(o.id); setGraded((g) => (g?.correct === false ? null : g)); }} />
                <span className="min-w-0 flex-1" dir="auto">{pick(o, locale)}</span>
                {done && picked && <Icon name="check" size={20} strokeWidth={2.4} />}
              </label>
            );
          })}
        </fieldset>
        <div ref={feedback} tabIndex={-1} className="focus:outline-none" aria-live="polite">
          {missing && <p className="flex items-center gap-2 font-semibold text-red-700"><Icon name="alert" size={16} />{t(locale, "learn.choose")}</p>}
          {error && <ErrorBox error={error} />}
          {graded?.correct === true && (
            <div className="settle-in rounded-xl border border-success-line bg-success-soft p-4">
              <p className="flex items-center gap-2 text-lg font-bold text-success"><Icon name="check" size={20} strokeWidth={2.4} />{t(locale, "learn.right")}</p>
              {graded.explanation && <p className="mt-1 text-base text-ink">{pick(graded.explanation, locale)}</p>}
              {after?.(graded)}
            </div>
          )}
          {graded?.correct === false && (
            <div className="rounded-xl border border-amber-300 bg-amber-50 p-4">
              <p className="flex items-center gap-2 text-base font-bold text-amber-900"><Icon name="info" size={18} />{t(locale, "learn.wrong")}</p>
              {graded.hint && <p className="mt-1 text-base text-ink"><span className="font-semibold">{t(locale, "learn.hint")} : </span>{pick(graded.hint, locale)}</p>}
            </div>
          )}
        </div>
        {!done && (
          <div>
            {graded?.correct === false
              ? <Button variant="primary" size="lg" onClick={() => { setChoice(null); setGraded(null); }}><Icon name="repeat" size={18} />{t(locale, "learn.try_again")}</Button>
              : <Button type="submit" variant="cta" size="lg" disabled={busy}>{t(locale, "learn.check")}</Button>}
          </div>
        )}
      </form>
    </section>
  );
}
