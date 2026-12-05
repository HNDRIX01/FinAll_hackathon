"""SIMULATED in-app transaction service (synthetic funds only; not a wallet, no real
payment rail, no deposits/payouts). Only this server-side service can produce
APP_SETTLED evidence; user uploads or entries can never claim it.

Lifecycle: initiated -> pending -> settled | failed. Refunds link to the original
settled payment. Pending/failed payments never enter realized cash flow.
Idempotency: same key + same payload returns the original; different payload -> 409.
Provider callbacks are idempotent per callback id."""

from __future__ import annotations

import hashlib
import json
import secrets
from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.audit import audit
from app.core.errors import Conflict, NotFound, ValidationFailed
from app.core.time import today, utcnow
from app.models import AppPayment, AppPaymentTransition, CanonicalEvent, EventEvidence
from app.services.evidence.flags import raise_flag
from app.services.evidence.policy import EvidenceFacts, assess_evidence
from app.services.evidence.posting import EventSpec, Poster, SourceInfo

KIND_MAP = {
    # kind: (direction, canonical kind, category)
    "sale": ("in", "sale", "app_sale"),
    "own_account_transfer": ("in", "transfer", "own_account_transfer"),
    "refund": ("out", "refund", "app_refund"),
}
MAX_DEMO_AMOUNT = 5_000_000  # 5,000 TND synthetic cap
SPLIT_MIN_COUNT = 3


def _payload_hash(payload: dict) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()


def create_payment(db: Session, *, actor_user_id: int, merchant_id: int, idempotency_key: str, kind: str,
                   amount_millimes: int, counterparty_label: str, outcome: str,
                   original_payment_id: int | None = None, value_date: date | None = None) -> tuple[AppPayment, bool]:
    """Returns (payment, created)."""
    if kind not in KIND_MAP:
        raise ValidationFailed(f"kind must be one of {sorted(KIND_MAP)}")
    if outcome not in ("settled", "pending", "failed"):
        raise ValidationFailed("outcome must be settled, pending or failed")
    if not 0 < amount_millimes <= MAX_DEMO_AMOUNT:
        raise ValidationFailed(f"amount_millimes must be between 1 and {MAX_DEMO_AMOUNT} (synthetic demo cap)")
    vd = value_date or today()
    if vd > today() or vd < today() - timedelta(days=400):
        raise ValidationFailed("value_date must be within the last 400 days and not in the future")
    payload = {"kind": kind, "amount_millimes": amount_millimes, "counterparty_label": counterparty_label,
               "outcome": outcome, "original_payment_id": original_payment_id, "value_date": vd.isoformat()}
    phash = _payload_hash(payload)
    existing = db.scalar(select(AppPayment).where(AppPayment.merchant_id == merchant_id,
                                                  AppPayment.idempotency_key == idempotency_key))
    if existing:
        if existing.payload_hash != phash:
            raise Conflict("Idempotency key already used with a different payload")
        return existing, False

    original = None
    if kind == "refund":
        if original_payment_id is None:
            raise ValidationFailed("Refund requires original_payment_id")
        original = db.get(AppPayment, original_payment_id)
        if original is None or original.merchant_id != merchant_id:
            raise NotFound("Original payment not found")
        if original.status != "settled" or original.kind != "sale":
            raise ValidationFailed("Only settled sales can be refunded")
        refunded = db.scalar(select(func.coalesce(func.sum(AppPayment.amount_millimes), 0)).where(
            AppPayment.original_payment_id == original.id, AppPayment.status.in_(("settled", "pending")))) or 0
        if refunded + amount_millimes > original.amount_millimes:
            raise ValidationFailed("Refunds would exceed the original payment amount")
    elif original_payment_id is not None:
        raise ValidationFailed("original_payment_id is only valid for refunds")

    direction, _, _ = KIND_MAP[kind]
    payment = AppPayment(merchant_id=merchant_id, idempotency_key=idempotency_key, payload_hash=phash,
                         provider_event_id=f"SIMPAY-{secrets.token_hex(8)}", kind=kind, direction=direction,
                         amount_millimes=amount_millimes, counterparty_label=counterparty_label[:80],
                         status="initiated", original_payment_id=original.id if original else None, value_date=vd)
    db.add(payment)
    db.flush()
    _transition(db, payment, "pending", callback_id=f"{payment.provider_event_id}:create")
    _post_event(db, payment, actor_user_id)
    if outcome in ("settled", "failed"):
        apply_callback(db, actor_user_id=actor_user_id, merchant_id=merchant_id, payment_id=payment.id,
                       callback_id=f"{payment.provider_event_id}:auto", status=outcome)
    audit(db, actor_user_id=actor_user_id, action="demo_payment.created", entity_type="app_payment",
          entity_id=payment.id, merchant_id=merchant_id,
          meta={"kind": kind, "amount_millimes": amount_millimes, "outcome": outcome, "simulated": True})
    _split_rule(db, merchant_id, payment)
    return payment, True


def _transition(db: Session, payment: AppPayment, to_status: str, callback_id: str) -> None:
    db.add(AppPaymentTransition(payment_id=payment.id, callback_id=callback_id, from_status=payment.status,
                                to_status=to_status))
    payment.status = to_status
    if to_status == "settled":
        payment.settled_at = utcnow()
    db.flush()


def _post_event(db: Session, payment: AppPayment, actor_user_id: int | None) -> CanonicalEvent:
    _, ckind, category = KIND_MAP[payment.kind]
    reverses = None
    if payment.original_payment_id:
        reverses = db.get(AppPayment, payment.original_payment_id).event_id
    spec = EventSpec(kind=ckind, category=category, flow=payment.direction, amount_millimes=payment.amount_millimes,
                     event_date=payment.value_date, status=payment.status if payment.status != "initiated" else "pending",
                     namespace="app", ref=payment.provider_event_id, simulated=True, reverses_event_id=reverses,
                     description=f"SIMULATED app {payment.kind} ({payment.counterparty_label})")
    if payment.status == "settled":
        facts = EvidenceFacts(source_kind="app_settled", trusted_server_event=True)
        src = SourceInfo(source_kind="app_settled", assessment=assess_evidence(facts), app_payment_id=payment.id,
                         simulated=True)
    else:
        # Not yet settled: recorded but not trusted cash; excluded from realized cash flow.
        facts = EvidenceFacts(source_kind="app_settled", critical_missing=["settlement"])
        src = SourceInfo(source_kind="app_settled", assessment=assess_evidence(facts), app_payment_id=payment.id,
                         simulated=True, review_status="pending_review")
    poster = Poster(db, payment.merchant_id, actor_user_id)
    event = poster.post(spec, src)
    payment.event_id = event.id
    db.flush()
    return event


def apply_callback(db: Session, *, actor_user_id: int | None, merchant_id: int, payment_id: int, callback_id: str,
                   status: str) -> AppPayment:
    """Simulated provider callback. Repeating a callback id is a no-op (idempotent)."""
    payment = db.get(AppPayment, payment_id)
    if payment is None or payment.merchant_id != merchant_id:
        raise NotFound("Payment not found")
    seen = db.scalar(select(AppPaymentTransition).where(AppPaymentTransition.payment_id == payment.id,
                                                        AppPaymentTransition.callback_id == callback_id))
    if seen:
        if seen.to_status != status:
            raise Conflict("Callback id already processed with a different status")
        return payment
    if status not in ("settled", "failed"):
        raise ValidationFailed("Callback status must be settled or failed")
    if payment.status != "pending":
        raise Conflict(f"Impossible transition {payment.status} -> {status}", code="impossible_transition")
    _transition(db, payment, status, callback_id)
    event = db.get(CanonicalEvent, payment.event_id)
    if status == "settled":
        facts = EvidenceFacts(source_kind="app_settled", trusted_server_event=True)
        src = SourceInfo(source_kind="app_settled", assessment=assess_evidence(facts), app_payment_id=payment.id,
                         simulated=True)
        poster = Poster(db, merchant_id, actor_user_id)
        # Settlement evidence for the same trusted record: mark event settled and attach evidence.
        event.status = "settled"
        event.canonical_state = "accepted"
        ev = poster._make_evidence(src)
        db.add(EventEvidence(event_id=event.id, evidence_id=ev.id, role="primary"))
        db.flush()
        poster.refresh_event(event)
    else:
        event.status = "failed"
        event.canonical_state = "rejected"
    audit(db, actor_user_id=actor_user_id, action="demo_payment.callback", entity_type="app_payment",
          entity_id=payment.id, merchant_id=merchant_id, meta={"status": status, "callback_id": callback_id})
    return payment


def _split_rule(db: Session, merchant_id: int, payment: AppPayment) -> None:
    same_day = db.scalars(select(AppPayment).where(
        AppPayment.merchant_id == merchant_id, AppPayment.counterparty_label == payment.counterparty_label,
        AppPayment.value_date == payment.value_date, AppPayment.kind == "sale")).all()
    if len(same_day) >= SPLIT_MIN_COUNT:
        raise_flag(db, merchant_id=merchant_id, rule_code="SPLIT_NATIVE_TRANSACTIONS",
                   explanation=(f"{len(same_day)} app sales from the same counterparty on {payment.value_date}. "
                                "Review signal for split or circular payments; not an accusation."),
                   dedup_key=f"SPLIT:{payment.counterparty_label}:{payment.value_date}",
                   event_ids=[p.event_id for p in same_day if p.event_id],
                   details={"count": len(same_day), "total_millimes": sum(p.amount_millimes for p in same_day)})


def ensure_owner(payment: AppPayment | None, merchant_id: int) -> AppPayment:
    if payment is None or payment.merchant_id != merchant_id:
        raise NotFound("Payment not found")
    return payment

