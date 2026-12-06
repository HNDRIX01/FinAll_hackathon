"""Review decisions on flags. Every action is audit logged with actor, time and reason.

Merchants may only take non-upgrading actions on their own data (keep the existing
value, exclude a record, dismiss an informational signal). Accepting quarantined
evidence or adopting an incoming conflicting value requires the reviewer role."""

from __future__ import annotations

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.audit import audit
from app.core.errors import Conflict, Forbidden, NotFound, ValidationFailed
from app.core.time import utcnow
from app.models import CanonicalEvent, EventEvidence, Evidence, ReviewFlag
from app.services.evidence.posting import (
    refresh_event_confidence,
    sync_obligation_state,
)

ACTIONS = {"keep_existing", "accept_incoming", "exclude", "accept", "dismiss"}
MERCHANT_ACTIONS = {"keep_existing", "exclude", "dismiss"}
DISMISSABLE = {"DUPLICATE_DOCUMENT", "REVENUE_SPIKE", "SPLIT_NATIVE_TRANSACTIONS", "DUPLICATE_EXTERNAL_REFERENCE",
               "INVALID_DATE", "INCONSISTENT_MERCHANT_IDENTITY", "MERCHANT_CORRECTION_REQUEST"}
CONFLICT_RULES = {"CONFLICTING_AMOUNTS", "IMPOSSIBLE_STATUS_TRANSITION"}


def get_flag(db: Session, flag_id: int, *, merchant_id: int | None) -> ReviewFlag:
    flag = db.get(ReviewFlag, flag_id)
    if flag is None or (merchant_id is not None and flag.merchant_id != merchant_id):
        raise NotFound("Review item not found")
    return flag


def affected_events(db: Session, flag: ReviewFlag) -> list[CanonicalEvent]:
    ids = set(flag.event_ids or [])
    if flag.evidence_ids:
        ids |= set(db.scalars(select(EventEvidence.event_id).where(
            EventEvidence.evidence_id.in_(flag.evidence_ids))).all())
    if flag.batch_id and flag.rule_code in ("LINE_SUM_MISMATCH", "INCONSISTENT_MERCHANT_IDENTITY"):
        ids |= set(db.scalars(select(EventEvidence.event_id).join(Evidence, Evidence.id == EventEvidence.evidence_id)
                              .where(Evidence.batch_id == flag.batch_id)).all())
    if not ids:
        return []
    return list(db.scalars(select(CanonicalEvent).where(CanonicalEvent.id.in_(ids),
                                                        CanonicalEvent.merchant_id == flag.merchant_id)).all())


def _links(db: Session, event_id: int) -> list[tuple[Evidence, EventEvidence]]:
    return list(db.execute(select(Evidence, EventEvidence).join(EventEvidence, EventEvidence.evidence_id == Evidence.id)
                           .where(EventEvidence.event_id == event_id)).all())


def _other_open_flags(db: Session, flag: ReviewFlag, event_id: int) -> bool:
    others = db.scalars(select(ReviewFlag).where(ReviewFlag.merchant_id == flag.merchant_id,
                                                 ReviewFlag.status == "open", ReviewFlag.id != flag.id,
                                                 ReviewFlag.rule_code.in_(CONFLICT_RULES))).all()
    return any(event_id in (o.event_ids or []) for o in others)


def resolve(db: Session, *, actor_user_id: int, actor_role: str, flag: ReviewFlag, action: str,
            reason: str) -> ReviewFlag:
    if action not in ACTIONS:
        raise ValidationFailed(f"action must be one of {sorted(ACTIONS)}")
    if not reason or len(reason.strip()) < 3:
        raise ValidationFailed("A reason is required for every review decision")
    if flag.status != "open":
        raise Conflict("Review item already resolved")
    if actor_role == "merchant" and action not in MERCHANT_ACTIONS:
        raise Forbidden("This decision requires an authorized reviewer")
    if action == "dismiss" and flag.rule_code not in DISMISSABLE:
        raise ValidationFailed("Material flags must be resolved with keep_existing, accept_incoming, accept or exclude")
    if action in ("keep_existing", "accept_incoming") and flag.rule_code not in CONFLICT_RULES:
        raise ValidationFailed(f"{action} applies only to conflicting-source flags")

    events = affected_events(db, flag)
    conflicting_ids = set(flag.evidence_ids or [])
    changed = []
    for ev in events:
        links = _links(db, ev.id)
        if action == "keep_existing":
            for e, link in links:
                if link.role == "conflicting" and e.id in conflicting_ids:
                    e.review_status = "rejected"
            if not _other_open_flags(db, flag, ev.id) and ev.canonical_state == "quarantined":
                ev.canonical_state = "accepted"
        elif action == "accept_incoming":
            incoming = (flag.details or {}).get("side_by_side", {}).get("incoming", {})
            if not incoming:
                raise ValidationFailed("No incoming values recorded on this flag")
            for e, link in links:
                if link.role == "conflicting" and e.id in conflicting_ids:
                    e.review_status = "accepted"
                    link.role = "primary"
                elif link.role in ("primary", "corroborating"):
                    e.review_status = "rejected"
                    e.reasons = [*e.reasons, "Superseded by reviewed conflicting source"]
            ev.amount_millimes = int(incoming["amount_millimes"])
            ev.event_date = date.fromisoformat(incoming["event_date"])
            ev.canonical_state = "accepted"
        elif action == "exclude":
            ev.canonical_state = "rejected"
            for e, link in links:
                if link.role == "conflicting" or flag.rule_code not in CONFLICT_RULES:
                    e.review_status = "rejected"
        elif action == "accept":
            for e, link in links:
                if link.role != "conflicting" and e.review_status in ("pending_review", "quarantined"):
                    e.review_status = "accepted"
            if ev.canonical_state in ("pending_review", "quarantined") and not _other_open_flags(db, flag, ev.id):
                ev.canonical_state = "accepted"
        db.flush()
        refresh_event_confidence(db, ev)
        sync_obligation_state(db, ev)
        changed.append({"event_id": ev.id, "state": ev.canonical_state, "amount_millimes": ev.amount_millimes})

    flag.status = "dismissed" if action == "dismiss" else "resolved"
    flag.resolution = action
    flag.resolution_reason = reason.strip()
    flag.resolved_by_user_id = actor_user_id
    flag.resolved_at = utcnow()
    audit(db, actor_user_id=actor_user_id, action="review.resolved", entity_type="review_flag", entity_id=flag.id,
          merchant_id=flag.merchant_id, meta={"action": action, "rule_code": flag.rule_code, "events": changed})
    return flag
