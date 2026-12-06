"use client";

// Record my activity (Phase 3 voice, D44). One objective: record a short clip. The microphone is requested only
// when the user presses the button, released after stop/cancel/leaving, and the clip is sent only after the
// user chooses to send it. Reading starts on the server; success opens the review page. Nothing is saved before
// the user confirms there.

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { Icon } from "@/components/Icon";
import { LocaleFrame } from "@/components/Locale";
import { Shell } from "@/components/Shell";
import { Button, ButtonLink, ErrorBox } from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import { t, type Locale } from "@/lib/i18n";

const MAX_SECONDS = 60;
const MAX_BYTES = 10 * 1024 * 1024;
const MIME_CANDIDATES = ["audio/webm;codecs=opus", "audio/webm", "audio/ogg;codecs=opus", "audio/mp4;codecs=mp4a.40.2", "audio/mp4"];

function pickMime(): string | undefined {
  if (typeof MediaRecorder === "undefined" || !MediaRecorder.isTypeSupported) return undefined;
  return MIME_CANDIDATES.find((m) => MediaRecorder.isTypeSupported(m));
}
const extOf = (type: string) => (type.includes("ogg") ? "ogg" : type.includes("mp4") ? "m4a" : type.includes("wav") ? "wav" : type.includes("mpeg") ? "mp3" : "webm");
const mmss = (s: number) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;

function voiceError(e: unknown): string {
  if (e instanceof ApiError) {
    if (e.code === "empty_audio") return "err.empty";
    if (e.code === "audio_too_long" || e.status === 413) return "err.too_long";
    if (e.code === "unsupported_audio") return "err.format";
    if (e.code === "provider_busy") return "err.busy";
    if (e.code === "rate_limited" || e.status === 429) return "err.limit";
    if (e.status === 503) return "err.unavailable";
  }
  if (e instanceof TypeError) return "err.network";
  return "err.generic";
}

type Phase = { k: "idle"; note?: string } | { k: "asking" } | { k: "recording" } | { k: "recorded"; blob: Blob; url: string; seconds: number }
  | { k: "sending"; blob: Blob; seconds: number } | { k: "error"; msg: string; blob?: Blob; seconds?: number };

function Recorder({ locale }: { locale: Locale }) {
  const router = useRouter();
  const [phase, setPhase] = useState<Phase>({ k: "idle" });
  const [elapsed, setElapsed] = useState(0);
  const [stage, setStage] = useState(0);
  const stream = useRef<MediaStream | null>(null);
  const rec = useRef<MediaRecorder | null>(null);
  const chunks = useRef<Blob[]>([]);
  const cancelled = useRef(false);
  const startedAt = useRef(0);
  const timer = useRef<number | null>(null);
  const abort = useRef<AbortController | null>(null);
  const fileInput = useRef<HTMLInputElement>(null);
  const focusRef = useRef<HTMLDivElement>(null);

  const release = () => {
    stream.current?.getTracks().forEach((tr) => tr.stop());
    stream.current = null;
    if (timer.current) { window.clearInterval(timer.current); timer.current = null; }
  };
  useEffect(() => () => { release(); abort.current?.abort(); }, []);
  useEffect(() => {
    if (phase.k !== "sending") return;
    const a = window.setTimeout(() => setStage(1), 1500);
    const b = window.setTimeout(() => setStage(2), 4000);
    return () => { window.clearTimeout(a); window.clearTimeout(b); };
  }, [phase.k]);
  useEffect(() => { if (phase.k === "recorded" || phase.k === "error" || (phase.k === "idle" && phase.note)) focusRef.current?.focus(); }, [phase]);
  useEffect(() => () => { if (phase.k === "recorded") URL.revokeObjectURL(phase.url); }, [phase]);

  async function start() {
    if (!window.isSecureContext) { setPhase({ k: "error", msg: "err.insecure" }); return; }
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined") { setPhase({ k: "error", msg: "err.unsupported" }); return; }
    setPhase({ k: "asking" });
    try {
      stream.current = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch (e) {
      release();
      const name = (e as DOMException).name;
      setPhase({ k: "error", msg: name === "NotFoundError" || name === "OverconstrainedError" ? "err.nomic"
        : name === "NotAllowedError" || name === "SecurityError" ? "err.denied"
          : name === "NotReadableError" || name === "AbortError" ? "err.micbusy" : "err.unsupported" });
      return;
    }
    const mime = pickMime();
    let r: MediaRecorder;
    try {
      r = new MediaRecorder(stream.current, mime ? { mimeType: mime } : undefined);
    } catch {
      release();
      setPhase({ k: "error", msg: "err.unsupported" });
      return;
    }
    rec.current = r;
    chunks.current = [];
    cancelled.current = false;
    r.ondataavailable = (ev) => { if (ev.data.size) chunks.current.push(ev.data); };
    r.onstop = () => {
      const seconds = (Date.now() - startedAt.current) / 1000;
      release();
      if (cancelled.current) return;
      const blob = new Blob(chunks.current, { type: r.mimeType || mime || "audio/webm" });
      if (blob.size < 2048 || seconds < 1) { setPhase({ k: "error", msg: "err.empty" }); return; }
      setPhase({ k: "recorded", blob, url: URL.createObjectURL(blob), seconds });
    };
    startedAt.current = Date.now();
    setElapsed(0);
    r.start(250);
    setPhase({ k: "recording" });
    timer.current = window.setInterval(() => {
      const s = (Date.now() - startedAt.current) / 1000;
      setElapsed(s);
      if (s >= MAX_SECONDS && r.state === "recording") r.stop();
    }, 250);
  }
  function stop() { if (rec.current?.state === "recording") rec.current.stop(); }
  function cancel() {
    cancelled.current = true;
    if (rec.current?.state === "recording") rec.current.stop();
    release();
    abort.current?.abort();
    setPhase({ k: "idle", note: "voice.cancelled" });
  }
  async function send(blob: Blob, seconds: number) {
    const ctrl = new AbortController();
    abort.current = ctrl;
    setStage(0);
    setPhase({ k: "sending", blob, seconds });
    try {
      const form = new FormData();
      form.append("audio", blob, `activity.${extOf(blob.type)}`);
      const d = await api<{ id: number }>("/voice/extract", { method: "POST", body: form, signal: ctrl.signal });
      if (ctrl.signal.aborted) return;
      router.push(`/merchant/voice/review#${d.id}`);
    } catch (e) {
      if (ctrl.signal.aborted || (e as Error).name === "AbortError") return;
      setPhase({ k: "error", msg: voiceError(e), blob, seconds });
    }
  }
  function onFile(files: FileList | null) {
    const f = files?.[0];
    if (!f) return;
    if (f.size > MAX_BYTES) { setPhase({ k: "error", msg: "err.too_long" }); return; }
    send(f, 0);
  }

  if (phase.k === "sending") {
    const stages = ["voice.reading1", "voice.reading2", "voice.reading3"];
    return (
      <section aria-labelledby="sending-title" className="rounded-[1.375rem] border border-line bg-paper p-6 sm:p-8">
        <h2 id="sending-title" className="text-xl font-bold text-navy">{t(locale, stages[stage])}</h2>
        <ol className="mt-5 flex flex-col gap-3">
          {stages.map((s, i) => (
            <li key={s} className={`flex items-center gap-3 ${i <= stage ? "font-semibold text-ink" : "text-ink-muted"}`}>
              <span className={`grid h-7 w-7 shrink-0 place-items-center rounded-full ${i < stage ? "bg-success-soft text-success" : i === stage ? "bg-navy text-ivory" : "bg-slate-100"}`}>
                {i < stage ? <Icon name="check" size={16} strokeWidth={2.4} /> : <span className={`h-2 w-2 rounded-full ${i === stage ? "animate-pulse bg-ivory" : "bg-slate-300"}`} />}
              </span>
              {t(locale, s)}
            </li>
          ))}
        </ol>
        <p className="sr-only" aria-live="polite">{t(locale, stages[stage])}</p>
        <p className="mt-5 text-[0.9375rem] text-ink-muted">{t(locale, "voice.reading_note")}</p>
        <div className="mt-5"><Button variant="secondary" onClick={cancel}>{t(locale, "cancel")}</Button></div>
      </section>
    );
  }

  return (
    <div className="flex flex-col gap-5">
      <div ref={focusRef} tabIndex={-1} className="focus:outline-none">
        {phase.k === "error" && (
          <div className="flex flex-col gap-2">
            <ErrorBox error={t(locale, phase.msg)} />
            {phase.blob && <div><Button variant="primary" onClick={() => send(phase.blob!, phase.seconds ?? 0)}><Icon name="repeat" size={17} />{t(locale, "retry")}</Button></div>}
          </div>
        )}
        {phase.k === "idle" && phase.note && <p role="status" className="rounded-xl border border-line bg-paper p-3 text-[0.9375rem] text-ink">{t(locale, phase.note)}</p>}
      </div>

      <section aria-labelledby="rec-title" className="flex flex-col items-center gap-5 rounded-[1.375rem] border border-line bg-paper px-5 py-8 text-center sm:py-10">
        <h2 id="rec-title" className="text-xl font-bold text-navy">{t(locale, "voice.prompt")}</h2>
        {(phase.k === "idle" || phase.k === "error" || phase.k === "asking") && (
          <>
            <button type="button" onClick={start} disabled={phase.k === "asking"}
              className="grid h-28 w-28 place-items-center rounded-full bg-crimson text-white shadow-[0_12px_32px_-18px_rgba(42,53,80,0.55)] transition-colors duration-150 hover:bg-crimson-hover disabled:opacity-60"
              aria-describedby="rec-limit">
              <Icon name="mic" size={44} strokeWidth={1.9} />
              <span className="sr-only">{t(locale, "voice.start")}</span>
            </button>
            <p className="text-lg font-bold text-ink">{phase.k === "asking" ? t(locale, "voice.asking") : t(locale, "voice.start")}</p>
            <p id="rec-limit" className="text-[0.9375rem] text-ink-muted">{t(locale, "voice.limit", { s: MAX_SECONDS })}</p>
          </>
        )}
        {phase.k === "recording" && (
          <>
            <p className="flex items-center gap-2 text-lg font-bold text-crimson" aria-live="polite"><span aria-hidden className="h-3 w-3 animate-pulse rounded-full bg-crimson" />{t(locale, "voice.recording")}</p>
            <p role="timer" aria-live="off" className="amount text-[3rem] font-extrabold leading-none text-navy">{mmss(elapsed)} <span className="text-xl text-ink-muted">/ {mmss(MAX_SECONDS)}</span></p>
            <div className="flex flex-col gap-2 sm:flex-row">
              <Button variant="primary" size="lg" onClick={stop}><span aria-hidden className="h-3.5 w-3.5 rounded-sm bg-ivory" />{t(locale, "voice.stop")}</Button>
              <Button variant="quiet" onClick={cancel}>{t(locale, "cancel")}</Button>
            </div>
          </>
        )}
        {phase.k === "recorded" && (
          <>
            <p className="text-[0.9375rem] font-semibold text-ink">{t(locale, "voice.listen")} · <span className="amount">{mmss(phase.seconds)}</span></p>
            <audio controls src={phase.url} className="w-full max-w-md" />
            <div className="flex w-full flex-col items-stretch gap-2 sm:w-auto sm:flex-row">
              <Button variant="cta" size="lg" onClick={() => send(phase.blob, phase.seconds)}><Icon name="send" size={20} strokeWidth={2} />{t(locale, "voice.send")}</Button>
              <Button variant="secondary" size="lg" onClick={start}><Icon name="repeat" size={18} />{t(locale, "voice.rerecord")}</Button>
              <Button variant="quiet" onClick={cancel}>{t(locale, "cancel")}</Button>
            </div>
          </>
        )}
      </section>

      <p className="flex items-start gap-2 text-[0.9375rem] text-ink-muted"><Icon name="lock" size={18} className="mt-0.5 shrink-0 text-teal-ink" />{t(locale, "voice.privacy")}</p>

      <section aria-labelledby="alt-title" className="rounded-2xl border border-line bg-paper p-4">
        <h2 id="alt-title" className="text-base font-bold text-navy">{t(locale, "voice.or")}</h2>
        <div className="mt-2 flex flex-wrap gap-2">
          <Button variant="secondary" size="sm" onClick={() => fileInput.current?.click()}><Icon name="upload" size={16} />{t(locale, "voice.upload")}</Button>
          <ButtonLink href="/merchant/records/add" variant="secondary" size="sm"><Icon name="pencil" size={16} />{t(locale, "voice.type")}</ButtonLink>
          <ButtonLink href="/merchant/records/add" variant="secondary" size="sm"><Icon name="camera" size={16} />{t(locale, "voice.scan")}</ButtonLink>
        </div>
        <input ref={fileInput} type="file" accept="audio/*,.webm,.ogg,.m4a,.mp3,.wav" aria-label={t(locale, "voice.upload")} className="hidden"
          onChange={(e) => { onFile(e.target.files); e.target.value = ""; }} />
      </section>
    </div>
  );
}

export default function VoicePage() {
  return (
    <Shell role="merchant" active="/merchant/records" back={{ href: "/merchant/records/new", label: "Add activity" }}>
      {() => (
        <div className="max-w-3xl">
          <LocaleFrame>
            {(locale) => (
              <>
                <div>
                  <h1 className="text-[1.75rem] font-extrabold leading-tight text-navy sm:text-[2rem]">{t(locale, "voice.title")}</h1>
                  <p className="mt-1 text-base text-ink-muted">{t(locale, "voice.intro")}</p>
                </div>
                <Recorder locale={locale} />
                <p className="text-sm text-ink-muted"><Link href="/merchant/voice/review" className="font-bold text-teal-ink">{t(locale, "review.waiting")}</Link></p>
              </>
            )}
          </LocaleFrame>
        </div>
      )}
    </Shell>
  );
}
