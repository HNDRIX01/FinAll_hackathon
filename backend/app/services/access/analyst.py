"""Purpose-bound analyst access to the full Phase 1 analytical dashboard.

The analyst role alone opens nothing: every applicant-level read requires an active access case
(own case, open, unexpired, at most 8 hours) bound to one applicant and a declared purpose.
Opening, viewing, drill-down and denials are audited. Analysts read; they cannot edit scores
or bypass verification (no write endpoints are exposed here)."""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.audit import audit
from app.core.errors import Forbidden, NotFound, ValidationFailed
from app.core.time import utcnow
from app.models import AccessRequest, AnalystAccessCase, AuditEvent, Merchant, User

MAX_CASE_HOURS = 8
PURPOSES = {
    "user_support_request": "The applicant asked for help with their records or report",
    "evidence_quality_review": "Review of evidence quality, reconciliation or review flags",
    "partner_report_verification": "Verify a report generated for an approved partner request",
    "compliance_audit": "Internal compliance or audit check",
}


def case_state(c: AnalystAccessCase) -> str:
    if c.closed_at is not None:
        return "closed"
    if c.expires_at <= utcnow():
        return "expired"
    return "active"


def open_case(db: Session, *, analyst: User, merchant_ref: str, purpose_code: str, justification: str,
              hours: int) -> AnalystAccessCase:
    if purpose_code not in PURPOSES:
        raise ValidationFailed("Unknown purpose", details={"allowed": sorted(PURPOSES)})
    if len(justification.strip()) < 10:
        raise ValidationFailed("Give a short justification (at least 10 characters), e.g. a ticket reference")
    if not 1 <= hours <= MAX_CASE_HOURS:
        raise ValidationFailed(f"Access cases last between 1 and {MAX_CASE_HOURS} hours")
    m = db.scalar(select(Merchant).where(Merchant.public_ref == merchant_ref.strip()))
    if m is None:
        raise NotFound("No applicant with this reference")
    now = utcnow()
    c = AnalystAccessCase(analyst_user_id=analyst.id, merchant_id=m.id, purpose_code=purpose_code,
                          justification=justification.strip()[:500], opened_at=now,
                          expires_at=now + timedelta(hours=hours))
    db.add(c)
    db.flush()
    audit(db, actor_user_id=analyst.id, action="analyst.case_opened", entity_type="analyst_access_case",
          entity_id=c.id, merchant_id=m.id, meta={"purpose": purpose_code, "hours": hours})
    return c


def active_case(db: Session, *, analyst: User, case_id: int, action: str) -> AnalystAccessCase:
    c = db.get(AnalystAccessCase, case_id)
    if c is None or c.analyst_user_id != analyst.id:
        audit(db, actor_user_id=analyst.id, action="analyst.access_denied", entity_type="analyst_access_case",
              entity_id=case_id, meta={"reason": "not_own_case", "attempted": action})
        raise NotFound("Access case not found")
    state = case_state(c)
    if state != "active":
        audit(db, actor_user_id=analyst.id, action="analyst.access_denied", entity_type="analyst_access_case",
              entity_id=c.id, merchant_id=c.merchant_id, meta={"reason": state, "attempted": action})
        raise Forbidden(f"This access case is {state}; open a new case with a purpose", code=f"case_{state}")
    audit(db, actor_user_id=analyst.id, action=f"analyst.{action}", entity_type="analyst_access_case",
          entity_id=c.id, merchant_id=c.merchant_id, meta={"purpose": c.purpose_code})
    return c


def close_case(db: Session, *, analyst: User, case_id: int) -> AnalystAccessCase:
    c = db.get(AnalystAccessCase, case_id)
    if c is None or c.analyst_user_id != analyst.id:
        raise NotFound("Access case not found")
    if c.closed_at is None:
        c.closed_at = utcnow()
        audit(db, actor_user_id=analyst.id, action="analyst.case_closed", entity_type="analyst_access_case",
              entity_id=c.id, merchant_id=c.merchant_id)
    return c


def case_out(db: Session, c: AnalystAccessCase) -> dict:
    m = db.get(Merchant, c.merchant_id)
    return {"id": c.id, "merchant_ref": m.public_ref, "display_name": m.display_name, "sector": m.sector,
            "purpose_code": c.purpose_code, "purpose_label": PURPOSES.get(c.purpose_code),
            "justification": c.justification, "opened_at": c.opened_at.isoformat(),
            "expires_at": c.expires_at.isoformat(), "closed_at": c.closed_at.isoformat() if c.closed_at else None,
            "state": case_state(c)}


def audit_trail(db: Session, merchant_id: int, limit: int = 150) -> list[dict]:
    rows = db.scalars(select(AuditEvent).where(AuditEvent.merchant_id == merchant_id)
                      .order_by(AuditEvent.id.desc()).limit(limit)).all()
    return [{"id": e.id, "action": e.action, "entity_type": e.entity_type, "entity_id": e.entity_id,
             "actor_user_id": e.actor_user_id, "created_at": e.created_at.isoformat(), "meta": e.meta} for e in rows]


def access_requests_for(db: Session, merchant_id: int) -> list[dict]:
    from app.services.access.requests import request_out

    rows = db.scalars(select(AccessRequest).where(AccessRequest.merchant_id == merchant_id)
                      .order_by(AccessRequest.id.desc())).all()
    return [request_out(db, r, for_partner=False) for r in rows]
