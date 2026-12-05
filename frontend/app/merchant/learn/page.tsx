"use client";

// Short local lessons with a quiz. Points once per lesson after a passed quiz; no score effect.

import { useState } from "react";
import { Shell } from "@/components/Shell";
import { Badge, Button, Card, ErrorBox, Notice, useApi } from "@/components/ui";
import { api } from "@/lib/api";

type Lesson = {
  code: string; title: string; minutes: number; body: string[]; quiz: { q: string; options: string[] }[];
  completed: boolean; reward_points: number; score_effect: string;
};
type QuizResult = { passed: boolean; correct: number; total: number; wrong_questions: number[]; message: string; points_awarded: number };

function LessonCard({ l, onDone }: { l: Lesson; onDone: () => void }) {
  const [answers, setAnswers] = useState<(number | null)[]>(l.quiz.map(() => null));
  const [result, setResult] = useState<QuizResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  async function submit() {
    setError(null);
    try {
      const r = await api<QuizResult>(`/learn/lessons/${l.code}/complete`, { method: "POST", json: { answers } });
      setResult(r);
      if (r.passed) onDone();
    } catch (e) { setError((e as Error).message); }
  }
  return (
    <Card title={l.title} actions={l.completed ? <Badge tone="green">✓ done</Badge> : <Badge tone="blue">{l.minutes} min · {l.reward_points} pts</Badge>}>
      <div className="flex flex-col gap-2 text-sm text-slate-800">{l.body.map((p) => <p key={p}>{p}</p>)}</div>
      <ol className="mt-3 flex flex-col gap-3">
        {l.quiz.map((q, qi) => (
          <li key={q.q}>
            <fieldset>
              <legend className={`text-sm font-medium ${result?.wrong_questions.includes(qi) ? "text-red-700" : "text-slate-900"}`}>{qi + 1}. {q.q}</legend>
              {q.options.map((o, oi) => (
                <label key={o} className="mt-1 flex items-center gap-2 text-sm">
                  <input type="radio" name={`${l.code}-${qi}`} checked={answers[qi] === oi}
                    onChange={() => setAnswers(answers.map((a, i) => (i === qi ? oi : a)))} />
                  {o}
                </label>
              ))}
            </fieldset>
          </li>
        ))}
      </ol>
      <div className="mt-3"><Button disabled={answers.some((a) => a === null)} onClick={submit}>Check my answers</Button></div>
      {result && <div className="mt-2"><Notice tone={result.passed ? "green" : "amber"}>{result.message} ({result.correct}/{result.total}){result.points_awarded ? ` +${result.points_awarded} points` : ""}</Notice></div>}
      <ErrorBox error={error} />
      <p className="mt-2 text-xs text-slate-500">{l.score_effect}</p>
    </Card>
  );
}

function Learn() {
  const { data, error, reload } = useApi<Lesson[]>("/learn/lessons");
  return (
    <div className="flex flex-col gap-4">
      <ErrorBox error={error} />
      <div className="grid gap-4 lg:grid-cols-3">{(data ?? []).map((l) => <LessonCard key={l.code} l={l} onDone={reload} />)}</div>
    </div>
  );
}

export default function LearnPage() {
  return <Shell role="merchant" active="/merchant/missions">{() => <Learn />}</Shell>;
}
