"""Voice accounting drafts (D42–D44): audio -> validated draft -> user review -> confirmation into the existing
canonical history as self-reported evidence. Voice never changes wallet or savings balances, never creates a
payment and never earns rewards."""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.audit import audit
from app.core.config import get_settings
from app.core.errors import Conflict, NotFound, RateLimited, ValidationFailed
from app.core.time import utcnow
from app.models import (
    CanonicalEvent,
    ImportBatch,
    ImportRow,
    KnownIssuer,
    Obligation,
    Partner,
    PaymentAllocation,
    User,
    VoiceDraft,
)
from app.services.evidence.policy import EvidenceFacts, assess_evidence
from app.services.evidence.posting import EventSpec, Poster, SourceInfo
from app.services.evidence.rules import run_portfolio_rules
from app.services.ingestion import records as rec
from app.services.voice import audio, validate
from app.services.wallet import clock

NAMESPACE = "voice"


def capture_date() -> date:
    """Africa/Tunis date of the real clock: financial history keeps real dates (the demo clock is Phase 2 only)."""
    return clock.local_date(utcnow())


def _slug(s: str | None) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (s or "").lower()).strip("-")[:40] or "unknown"


# ------------------------------------------------------------------ create
def create_draft(db: Session, *, user: User, content: bytes, extractor, now: datetime) -> VoiceDraft:
    s = get_settings()
    recent = db.scalar(select(func.count(VoiceDraft.id)).where(VoiceDraft.user_id == user.id,
                                                              VoiceDraft.created_at >= now - timedelta(hours=1))) or 0
    if recent >= s.voice_rate_limit_per_hour:
        raise RateLimited("Too many recordings in the last hour. Try again later.")
    mime, seconds = audio.check(content, max_bytes=s.voice_max_bytes, max_seconds=s.voice_max_seconds,
                                unknown_duration_max_bytes=s.voice_unknown_duration_max_bytes)
    cap = capture_date()
    extraction = extractor.extract_audio(content, mime, cap)  # audio is not stored or logged
    entries = [validate.suggest_date(validate.new_entry(a), cap) for a in extraction.activities]
    draft = VoiceDraft(user_id=user.id, merchant_id=user.merchant_id, status="open", capture_date=cap,
                       provider=getattr(extractor, "name", "unknown"), audio_mime=mime, audio_bytes=len(content),
                       audio_seconds=round(seconds) if seconds is not None else None,
                       transcript=(extraction.transcript or None), warnings=list(extraction.warnings)[:12],
                       entries=entries, created_at=now, updated_at=now)
    db.add(draft)
    db.flush()
    audit(db, actor_user_id=user.id, action="voice.draft_created", entity_type="voice_draft", entity_id=draft.id,
          merchant_id=user.merchant_id, meta={"entries": len(entries), "provider": draft.provider, "mime": mime})
    return draft


def get_owned(db: Session, user: User, draft_id: int) -> VoiceDraft:
    d = db.get(VoiceDraft, draft_id)
    if d is None or d.user_id != user.id:
        raise NotFound("Recording not found")
    return d


# ------------------------------------------------------------------ read model
def _ns_label(db: Session, ns: str, ref: str) -> str:
    p = db.get(Partner, ns)
    if p is not None:
        return p.display_name.split(" (")[0]
    if ns.startswith("issuer:"):
        ki = db.scalar(select(KnownIssuer).where(KnownIssuer.tax_identifier == ns.split(":", 1)[1]))
        if ki is not None:
            return ki.name.split(" (")[0]
    if ns.startswith(("issuer-name:", "voice-cp:")):
        return ns.split(":", 1)[1].replace("-", " ").title()
    return ref


def open_obligations(db: Session, merchant_id: int, amount: int | None) -> list[dict]:
    rows = db.scalars(select(Obligation).where(Obligation.merchant_id == merchant_id,
                                               Obligation.canonical_state == "accepted")).all()
    paid = dict(db.execute(select(PaymentAllocation.obligation_id, func.sum(PaymentAllocation.amount_millimes))
                           .group_by(PaymentAllocation.obligation_id)).all())
    out = []
    for ob in rows:
        left = ob.amount_due_millimes - int(paid.get(ob.id) or 0)
        if left > 0:
            out.append({"obligation_id": ob.id, "counterparty": _ns_label(db, ob.counterparty_namespace, ob.reference),
                        "reference": ob.reference, "issued_date": ob.issued_date.isoformat(),
                        "outstanding_millimes": left})
    out.sort(key=lambda x: abs(x["outstanding_millimes"] - (amount or 0)) if amount else -x["outstanding_millimes"])
    return out[:5]


def duplicate_candidates(db: Session, merchant_id: int, draft_id: int, e: dict) -> list[dict]:
    from app.services.history import TITLES

    amounts = {a for a in (e.get("amount_millimes"), e.get("paid_millimes")) if isinstance(a, int) and a > 0}
    if not amounts or not e.get("event_date") or e.get("direction") not in ("in", "out"):
        return []
    try:
        d = date.fromisoformat(e["event_date"])
    except ValueError:
        return []
    q = (select(CanonicalEvent).where(CanonicalEvent.merchant_id == merchant_id,
                                      CanonicalEvent.amount_millimes.in_(amounts),
                                      CanonicalEvent.event_date.between(d - timedelta(days=2), d + timedelta(days=2)),
                                      CanonicalEvent.canonical_state != "rejected")
         .order_by(CanonicalEvent.event_date.desc()).limit(10))
    out = []
    for ev in db.scalars(q).all():
        if ev.external_namespace == NAMESPACE and ev.external_ref.startswith(f"{draft_id}:"):
            continue
        if ev.flow != e["direction"] and not (e["direction"] == "out" and ev.kind == "purchase_invoice"):
            continue
        out.append({"event_id": ev.id, "title": TITLES.get(ev.category, ev.kind.replace("_", " ").capitalize()),
                    "date": ev.event_date.isoformat(), "amount_millimes": ev.amount_millimes})
    return out[:3]


def draft_out(db: Session, d: VoiceDraft) -> dict:
    entries = []
    for e in d.entries or []:
        blocking, notes = validate.check(e, d.capture_date)
        extra = {}
        if e["status"] == "pending":
            extra["duplicates"] = duplicate_candidates(db, d.merchant_id, d.id, e)
            if e.get("kind") == "supplier_payment":
                extra["obligations"] = open_obligations(db, d.merchant_id, e.get("amount_millimes"))
        entries.append({**{k: v for k, v in e.items() if k != "original"}, "blocking": blocking, "notes": notes,
                        **extra})
    return {"id": d.id, "status": d.status, "capture_date": d.capture_date.isoformat(), "transcript": d.transcript,
            "warnings": d.warnings or [], "audio_seconds": d.audio_seconds, "provider": d.provider,
            "created_at": d.created_at.isoformat(timespec="seconds") + "Z", "entries": entries,
            "pending": sum(1 for e in entries if e["status"] == "pending"),
            "self_reported_note": "Voice entries are information you provide (self-reported). They never move "
                                  "money in your wallet."}


def list_open(db: Session, user: User) -> list[dict]:
    rows = db.scalars(select(VoiceDraft).where(VoiceDraft.user_id == user.id, VoiceDraft.status == "open")
                      .order_by(VoiceDraft.id.desc()).limit(20)).all()
    return [{"id": d.id, "capture_date": d.capture_date.isoformat(),
             "pending": sum(1 for e in d.entries or [] if e["status"] == "pending"),
             "created_at": d.created_at.isoformat(timespec="seconds") + "Z"} for d in rows]


# ------------------------------------------------------------------ confirm
def _src(batch: ImportBatch, row: ImportRow) -> SourceInfo:
    facts = EvidenceFacts(source_kind="voice_entry", merchant_reviewed=True,
                          self_reported_base=get_settings().voice_source_confidence)
    return SourceInfo(source_kind="voice_entry", assessment=assess_evidence(facts), batch_id=batch.id, row_id=row.id)


def _post_entry(db: Session, poster: Poster, d: VoiceDraft, e: dict, src: SourceInfo, batch: ImportBatch) -> None:
    kind, flow, status = e["kind"], e["direction"], e["payment_status"]
    amount, paid, out = e["amount_millimes"], e.get("paid_millimes") or 0, e.get("outstanding_millimes") or 0
    day = date.fromisoformat(e["event_date"])
    ref = f"{d.id}:{e['entry_id']}"
    desc = f"Voice: {e['description']}"[:120]

    def post(kind_: str, category: str, flow_: str, amt: int, suffix: str = "", status_: str = "settled"):
        return poster.post(EventSpec(kind=kind_, category=category, flow=flow_, amount_millimes=amt, event_date=day,
                                     status=status_, namespace=NAMESPACE, ref=ref + suffix, description=desc), src)

    if kind in ("sale", "customer_payment"):
        if kind == "customer_payment" or status in ("paid", "not_applicable"):
            post("sale", "cash_sale", "in", amount)
        elif status == "unpaid":
            post("sale", "credit_sale", "noncash", amount, status_="documented")
        else:  # partial
            post("sale", "cash_sale", "in", paid, ":paid")
            post("sale", "credit_sale", "noncash", out, ":owed", status_="documented")
    elif kind in ("purchase", "expense"):
        if status == "paid":
            post("payment", "operating_expense", "out", amount)
        else:  # unpaid or partial: a bill to pay, never cash out for the unpaid part
            inv = {"provider_id": f"voice-cp:{_slug(e.get('counterparty'))}", "invoice_id": f"VOICE-{ref}",
                   "invoice_date": day.isoformat(), "due_date": None, "total_millimes": amount,
                   "payments": ([{"payment_ref": f"VOICE-{ref}-PAID", "paid_date": day.isoformat(),
                                  "amount_millimes": paid}] if status == "partial" and paid > 0 else [])}
            rec.post_supplier_invoice(poster, inv, src, src)
    elif kind == "supplier_payment":
        ob_id = e.get("link_obligation_id")
        ob = db.get(Obligation, int(ob_id)) if ob_id else None
        if ob is not None:
            ev = poster.post(EventSpec(kind="payment", category="supplier_payment", flow="out", amount_millimes=amount,
                                       event_date=day, status="settled", namespace=ob.counterparty_namespace,
                                       ref=f"voice:{ref}", description=desc), src)
            if ev is not None:
                poster.allocate_payment(ob, ev, amount, day, batch.id)
        else:
            post("payment", "supplier_payment", "out", amount)
    elif kind == "deposit":
        post("transfer", "customer_advance", "in", amount)
    elif kind == "loan":
        if flow == "in":
            post("transfer", "financing_proceeds", "in", amount)
        else:
            post("payment", "loan_repayment", "out", amount)
    elif kind == "savings":
        post("transfer", "external_savings", "out", amount)
    elif kind == "transfer":
        post("transfer", "p2p_transfer_in" if flow == "in" else "p2p_transfer_out", flow, amount)
    else:  # other
        post("transfer", "other_inflow" if flow == "in" else "other_outflow", flow, amount)


def confirm(db: Session, *, user: User, draft_id: int, edits: list[dict], selected: list[str], removed: list[str],
            idempotency_key: str, now: datetime) -> dict:
    d = get_owned(db, user, draft_id)
    prior = db.scalar(select(ImportBatch).where(ImportBatch.merchant_id == user.merchant_id,
                                                ImportBatch.source_kind == "voice",
                                                ImportBatch.idempotency_key == idempotency_key))
    if prior is not None:  # same request again (double click, retry after a network error)
        return {"batch_id": prior.id, "replayed": True, "confirmed": prior.summary.get("entry_ids", []),
                **draft_out(db, d)}
    if d.status == "cancelled":
        raise Conflict("This recording was removed", code="draft_cancelled")
    by_id = {e["entry_id"]: e for e in d.entries or []}
    unknown = (set(selected) | set(removed) | {x.get("entry_id") for x in edits}) - set(by_id)
    if unknown:
        raise ValidationFailed("Some entries do not belong to this recording", code="unknown_entry")
    if set(selected) & set(removed):
        raise ValidationFailed("An entry cannot be both confirmed and removed")
    entries = []
    for e in d.entries or []:
        e = dict(e)
        edit = next((x for x in edits if x.get("entry_id") == e["entry_id"]), None)
        if edit and e["status"] == "pending":
            e = validate.apply_edits(e, edit)
        if e["entry_id"] in removed and e["status"] == "pending":
            e["status"] = "removed"
        entries.append(e)
    chosen = [e for e in entries if e["entry_id"] in selected]
    if any(e["status"] != "pending" for e in chosen):
        raise Conflict("Some entries were already saved or removed. Reload the recording.", code="entry_not_pending")
    problems = {e["entry_id"]: [b["code"] for b in validate.check(e, d.capture_date)[0]] for e in chosen}
    problems = {k: v for k, v in problems.items() if v}
    if problems:
        raise ValidationFailed("Some entries still need an answer before they can be saved",
                               code="entries_incomplete", details={"entries": problems})
    for e in chosen:
        if e.get("link_obligation_id"):
            ob = db.get(Obligation, int(e["link_obligation_id"]))
            if ob is None or ob.merchant_id != user.merchant_id:
                raise ValidationFailed("That bill is not yours", code="obligation_not_found")
    batch_id = None
    if chosen:
        batch = ImportBatch(merchant_id=user.merchant_id, source_kind="voice", status="confirmed",
                            idempotency_key=idempotency_key, created_by_user_id=user.id, confirmed_at=now,
                            header={"voice_draft_id": d.id, "capture_date": d.capture_date.isoformat(),
                                    "provider": d.provider, "self_reported": True},
                            summary={"entry_ids": [e["entry_id"] for e in chosen], "rows": len(chosen)})
        db.add(batch)
        db.flush()
        poster = Poster(db, user.merchant_id, user.id)
        for i, e in enumerate(chosen):
            row = ImportRow(batch_id=batch.id, row_index=i, record_type="voice_activity",
                            raw={"original": e.get("original"), "voice_draft_id": d.id},
                            normalized={k: e.get(k) for k in ("description", "kind", "direction", "amount_millimes",
                                                              "paid_millimes", "outstanding_millimes", "event_date",
                                                              "payment_status", "counterparty")},
                            errors=[], warnings=[], status="valid", corrected_fields=validate.corrected_fields(e))
            db.add(row)
            db.flush()
            _post_entry(db, poster, d, e, _src(batch, row), batch)
            e["status"], e["batch_id"] = "confirmed", batch.id
        run_portfolio_rules(db, user.merchant_id)
        batch.summary = {**batch.summary, "posting": poster.stats.as_dict()}
        batch_id = batch.id
    d.entries = entries
    if all(e["status"] != "pending" for e in entries):
        d.status = "confirmed"
    d.updated_at = now
    db.flush()
    audit(db, actor_user_id=user.id, action="voice.confirmed", entity_type="voice_draft", entity_id=d.id,
          merchant_id=user.merchant_id, meta={"confirmed": len(chosen), "removed": len(removed), "batch_id": batch_id})
    return {"batch_id": batch_id, "replayed": False, "confirmed": [e["entry_id"] for e in chosen], **draft_out(db, d)}


def cancel(db: Session, *, user: User, draft_id: int, now: datetime) -> dict:
    d = get_owned(db, user, draft_id)
    if d.status == "open":
        d.status = "cancelled"
        d.transcript = None  # nothing of the recording is kept once the user drops it
        d.entries = [{**e, "status": "removed"} if e["status"] == "pending" else e for e in d.entries or []]
        d.updated_at = now
        audit(db, actor_user_id=user.id, action="voice.cancelled", entity_type="voice_draft", entity_id=d.id,
              merchant_id=user.merchant_id)
    return {"id": d.id, "status": d.status}
