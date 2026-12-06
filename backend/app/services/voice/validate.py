"""Deterministic checks on voice drafts (D44). The model proposes; these rules decide what still needs the
user's answer before an entry can be confirmed. They run on the extracted draft and again, server-side, on the
user's edited entries at confirmation. Codes are translated by the UI; nothing here guesses a value."""

from __future__ import annotations

import re
import uuid
from datetime import date, timedelta

from app.services.voice.schema import VoiceActivityDraft

IN_KINDS = {"sale", "customer_payment", "deposit"}
OUT_KINDS = {"purchase", "expense", "supplier_payment", "savings"}
PAYMENT_KINDS = {"supplier_payment", "customer_payment", "deposit", "loan", "savings", "transfer"}
STATUS_KINDS = {"sale", "purchase", "expense"}
KINDS = {"sale", "purchase", "expense", "supplier_payment", "customer_payment", "deposit", "loan", "transfer",
         "savings", "other"}
STATUSES = {"paid", "unpaid", "partial", "unknown", "not_applicable"}
EDITABLE = ("description", "kind", "direction", "amount_millimes", "paid_millimes", "outstanding_millimes",
            "event_date", "payment_status", "counterparty", "amount_confirmed", "date_confirmed",
            "link_obligation_id")

# Tunisian colloquial scale words that usually count millimes (خمسين ألف = 50 DT, مليون = 1000 DT).
SCALE = re.compile(r"(ألف|الف|آلاف|الاف|الآف|\balf\b|\belf\b|\bmille\b|مليون|ملاين|ملايين|\bmelyoun\b|\bmalyoun\b|"
                   r"\bmillion)", re.IGNORECASE)
UNIT = re.compile(r"(دينار|دنانير|دينارات|\bdinars?\b|\bdt\b|د\.ت|\btnd\b|مليم|\bmillimes?\b)", re.IGNORECASE)
DOUBT = re.compile(r"(\bولا\b|\bwala\b|\bwalla\b|ou bien|مانيش متأكد|مش متأكد|موش متأكد|\bmanich\b|pas s[uû]r|"
                   r"تقريب|\benviron\b|à peu près|a peu pres|\?)", re.IGNORECASE)


def new_entry(d: VoiceActivityDraft) -> dict:
    original = d.model_dump(mode="json")
    e = {
        "entry_id": uuid.uuid4().hex[:12],
        "status": "pending",  # pending | confirmed | removed
        "description": d.description.strip()[:200] or "Activity",
        "raw_amount_phrase": d.raw_amount_phrase,
        "kind": d.kind, "direction": d.direction,
        "amount_millimes": d.amount_millimes, "paid_millimes": d.paid_millimes,
        "outstanding_millimes": d.outstanding_millimes,
        "event_date": d.event_date.isoformat() if d.event_date else None,
        "date_suggested": d.event_date is None,
        "payment_status": d.payment_status, "counterparty": d.counterparty,
        "model_questions": list(d.clarification),
        "amount_confirmed": False, "date_confirmed": False, "link_obligation_id": None,
        "batch_id": None, "original": original,
    }
    return normalize(e)


def normalize(e: dict) -> dict:
    """Fill only what follows with certainty from the stated facts; never a guessed amount or date."""
    kind = e.get("kind")
    if e.get("direction") in (None, "unknown", "none"):
        if kind in IN_KINDS:
            e["direction"] = "in"
        elif kind in OUT_KINDS:
            e["direction"] = "out"
    if kind in PAYMENT_KINDS and e.get("payment_status") in (None, "unknown"):
        e["payment_status"] = "not_applicable"
    amount, paid, out = e.get("amount_millimes"), e.get("paid_millimes"), e.get("outstanding_millimes")
    status = e.get("payment_status")
    if status == "paid" and amount is not None:
        e["paid_millimes"], e["outstanding_millimes"] = amount, 0
    elif status == "unpaid" and amount is not None:
        e["paid_millimes"], e["outstanding_millimes"] = 0, amount
    elif status == "partial":
        if amount is None and paid is not None and out is not None:
            e["amount_millimes"] = paid + out
        elif amount is not None and paid is not None and out is None and paid < amount:
            e["outstanding_millimes"] = amount - paid
        elif amount is not None and out is not None and paid is None and out < amount:
            e["paid_millimes"] = amount - out
    return e


def check(e: dict, capture: date) -> tuple[list[dict], list[dict]]:
    """Return (blocking, notes). Each item is {"code", **params}; blocking items prevent confirmation."""
    blocking: list[dict] = []
    notes: list[dict] = []
    kind, status = e.get("kind"), e.get("payment_status")
    amount, paid, out = e.get("amount_millimes"), e.get("paid_millimes"), e.get("outstanding_millimes")
    if kind not in KINDS:
        blocking.append({"code": "kind_unknown"})
    if e.get("direction") not in ("in", "out"):
        blocking.append({"code": "direction_unknown"})
    if not isinstance(amount, int) or amount <= 0:
        blocking.append({"code": "amount_missing"})
    confirmed = bool(e.get("amount_confirmed"))
    phrase = " ".join(str(x or "") for x in (e.get("raw_amount_phrase"), (e.get("original") or {}).get("description")))
    if not confirmed and isinstance(amount, int) and amount > 0:
        if DOUBT.search(e.get("raw_amount_phrase") or ""):
            blocking.append({"code": "amount_doubt", "phrase": e.get("raw_amount_phrase")})
        elif SCALE.search(phrase) and not UNIT.search(e.get("raw_amount_phrase") or ""):
            blocking.append({"code": "amount_unit", "phrase": e.get("raw_amount_phrase"), "amount_millimes": amount})
    if kind in STATUS_KINDS and status not in ("paid", "unpaid", "partial"):
        blocking.append({"code": "status_unknown"})
    if status == "partial":
        if not isinstance(paid, int) or not isinstance(out, int):
            blocking.append({"code": "partial_incomplete"})
        elif not isinstance(amount, int) or paid <= 0 or out <= 0 or paid + out != amount:
            blocking.append({"code": "partial_mismatch"})
    d = None
    if e.get("event_date"):
        try:
            d = date.fromisoformat(str(e["event_date"]))
        except ValueError:
            blocking.append({"code": "date_invalid"})
    if d is None and not any(b["code"] == "date_invalid" for b in blocking):
        blocking.append({"code": "date_missing"})
    elif d is not None:
        if d > capture:
            blocking.append({"code": "date_future"})
        elif e.get("date_suggested") and not e.get("date_confirmed"):
            blocking.append({"code": "date_unconfirmed"})
        elif d < capture - timedelta(days=400):
            notes.append({"code": "date_old"})
    return blocking, notes


def suggest_date(e: dict, capture: date) -> dict:
    """Unspecified date: propose the capture date, visibly marked, never accepted without the user's yes."""
    if not e.get("event_date"):
        e["event_date"] = capture.isoformat()
        e["date_suggested"] = True
    return e


def apply_edits(stored: dict, edit: dict) -> dict:
    merged = dict(stored)
    for k in EDITABLE:
        if k in edit:
            merged[k] = edit[k]
    if "event_date" in edit and edit["event_date"] != stored.get("event_date"):
        merged["date_confirmed"] = True  # the user typed or picked the date
    if "amount_millimes" in edit and edit["amount_millimes"] != stored.get("amount_millimes"):
        merged["amount_confirmed"] = True  # the user typed the amount
    if merged.get("kind") not in KINDS:
        merged["kind"] = "unknown"
    if merged.get("payment_status") not in STATUSES:
        merged["payment_status"] = "unknown"
    return normalize(merged)


def corrected_fields(e: dict) -> list[str]:
    o = e.get("original") or {}
    return [k for k in ("kind", "direction", "amount_millimes", "paid_millimes", "outstanding_millimes",
                        "event_date", "payment_status", "counterparty", "description") if e.get(k) != o.get(k)]
