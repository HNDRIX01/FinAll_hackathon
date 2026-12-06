"""Evaluate voice extraction with the configured Gemini model (PHASE_3.md P3-1). Calls the live API.

    python scripts/voice_eval.py --text               # the 12 transcript fixtures (extraction, not ASR)
    python scripts/voice_eval.py --audio a.wav b.webm # real clips; prints what was extracted, no expectations

Requires EXTRACTION_PROVIDER=gemini and GEMINI_API_KEY in backend/.env. Synthetic or consenting speakers only.
Prints a compact JSON report; never prints the key. Results are recorded by hand in PROGRESS.md."""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import get_settings  # noqa: E402
from app.services.voice import audio, validate  # noqa: E402
from app.services.voice.extractor import GeminiVoiceExtractor  # noqa: E402
from app.services.voice.service import capture_date  # noqa: E402

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "voice" / "transcripts.json"


def summarize(extraction, cap):
    entries = [validate.suggest_date(validate.new_entry(a), cap) for a in extraction.activities]
    out = []
    for e in entries:
        blocking, _ = validate.check(e, cap)
        out.append({"kind": e["kind"], "dir": e["direction"], "amount": e["amount_millimes"],
                    "paid": e["paid_millimes"], "owed": e["outstanding_millimes"], "status": e["payment_status"],
                    "phrase": e["raw_amount_phrase"],
                    "blocking": [b["code"] for b in blocking if b["code"] != "date_unconfirmed"]})
    return out


def grade(case, items):
    x = case["expect"]
    checks = {}
    if "count" in x:
        checks["count"] = len(items) == x["count"]
    if "count_any" in x:
        checks["count"] = len(items) in x["count_any"]
    if "amounts" in x:
        checks["amounts"] = sorted(i["amount"] or 0 for i in items) == sorted(x["amounts"])
    if "amounts_any" in x and items:
        checks["amounts"] = all(i["amount"] in x["amounts_any"] for i in items)
    if "kinds" in x:
        checks["kinds"] = sorted(i["kind"] for i in items) == sorted(x["kinds"])
    if "kinds_any" in x:
        checks["kinds"] = all(i["kind"] in x["kinds_any"] for i in items)
    if "statuses" in x:
        checks["status"] = [i["status"] for i in items] == x["statuses"]
    if "paid" in x:
        checks["paid"] = [i["paid"] for i in items] == x["paid"]
    if "outstanding" in x:
        checks["outstanding"] = [i["owed"] for i in items] == x["outstanding"]
    if x.get("must_block"):
        checks["blocked"] = bool(items) and all(i["blocking"] for i in items)
    if x.get("must_block_or_empty"):
        checks["blocked"] = not items or all(i["blocking"] for i in items)
    return checks


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--text", action="store_true")
    ap.add_argument("--audio", nargs="*", default=[])
    args = ap.parse_args()
    s = get_settings()
    ex = GeminiVoiceExtractor(s)
    cap = capture_date()
    report = {"model": ex.model, "capture_date": cap.isoformat(), "text": [], "audio": []}
    if args.text:
        for case in json.loads(FIX.read_text(encoding="utf-8"))["cases"]:
            t0 = time.time()
            try:
                r = ex.extract_text(case["text"], cap)
                items = summarize(r, cap)
                checks = grade(case, items)
                report["text"].append({"id": case["id"], "ok": all(checks.values()), "checks": checks,
                                       "items": items, "warnings": r.warnings[:2],
                                       "seconds": round(time.time() - t0, 1)})
            except Exception as exc:  # noqa: BLE001
                report["text"].append({"id": case["id"], "ok": False, "error": f"{type(exc).__name__}: {exc}"[:200]})
    for path in args.audio:
        content = Path(path).read_bytes()
        t0 = time.time()
        try:
            mime, seconds = audio.check(content, max_bytes=s.voice_max_bytes, max_seconds=s.voice_max_seconds,
                                        unknown_duration_max_bytes=s.voice_unknown_duration_max_bytes)
            r = ex.extract_audio(content, mime, cap)
            report["audio"].append({"file": Path(path).name, "mime": mime, "seconds_header": seconds,
                                    "transcript": r.transcript, "items": summarize(r, cap),
                                    "warnings": r.warnings[:2], "latency": round(time.time() - t0, 1)})
        except Exception as exc:  # noqa: BLE001
            report["audio"].append({"file": Path(path).name, "error": f"{type(exc).__name__}: {exc}"[:200]})
    if report["text"]:
        report["text_passed"] = f"{sum(1 for c in report['text'] if c['ok'])}/{len(report['text'])}"
    print(json.dumps(report, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
