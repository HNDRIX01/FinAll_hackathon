"""Partner access requests: explicit, scoped, time-limited, applicant-specific consent.

pending -> approved | declined | expired;  approved -> revoked | expired.
No report exists before approval. Approval creates an immutable snapshot (unchanged Phase 1
computation) plus a ShareGrant carrying the approved scope; the applicant may narrow but never
widen the requested scope. Every request, decision, read, revocation and expiry is audited.
Nothing is transmitted automatically after a payment, mission, import or score change."""

from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.audit import audit
from app.core.errors import Conflict, Forbidden, NotFound, ValidationFailed
from app.core.time import today, utcnow
from app.models import AccessRequest, AssessmentSnapshot, Institution, Merchant, ShareGrant, User
from app.services.access import reports
from app.services.ingestion.importer import default_window
from app.services.passports import service as passports

MAX_REQUEST_DAYS = 90
RESPOND_WITHIN_DAYS = 14


def _get_verified_institution(db: Session, institution_id: int) -> Institution:
    inst = db.get(Institution, institution_id)
    if inst is None:
        raise NotFound("Institution not found")
    if not inst.verified:
        raise Forbidden("Only verified partners can request or receive assessments", code="partner_not_verified")
    return inst


def create(db: Session, *, actor: User, merchant_ref: str, purpose: str, scope_items: list[str],
           duration_days: int) -> AccessRequest:
    inst = _get_verified_institution(db, actor.institution_id)
    if not 1 <= duration_days <= MAX_REQUEST_DAYS:
        raise ValidationFailed(f"Access duration must be between 1 and {MAX_REQUEST_DAYS} days")
    if len(purpose.strip()) < 10:
        raise ValidationFailed("State the financing purpose (at least 10 characters)")
    scope = reports.encode_scope(scope_items)
    merchant = db.scalar(select(Merchant).where(Merchant.public_ref == merchant_ref.strip()))
    if merchant is None:
        # Exact reference only: there is no browse-all applicant directory for partners.
        raise NotFound("No applicant with this reference")
    sweep(db)
    dup = db.scalar(select(AccessRequest).where(AccessRequest.institution_id == inst.id,
                                                AccessRequest.merchant_id == merchant.id,
                                                AccessRequest.status == "pending"))
    if dup:
        raise Conflict("A request to this applicant is already waiting for an answer", code="request_pending")
    now = utcnow()
    req = AccessRequest(institution_id=inst.id, merchant_id=merchant.id, requested_by_user_id=actor.id,
                        purpose=purpose.strip()[:500], scope=scope, duration_days=duration_days, status="pending",
                        created_at=now, respond_by=now + timedelta(days=RESPOND_WITHIN_DAYS))
    db.add(req)
    db.flush()
    audit(db, actor_user_id=actor.id, action="access_request.created", entity_type="access_request",
          entity_id=req.id, merchant_id=merchant.id,
          meta={"institution_id": inst.id, "scope": scope, "duration_days": duration_days})
    return req


def sweep(db: Session, now: datetime | None = None) -> int:
    """Lazily settle states that depend on time (no scheduler): unanswered requests lapse;
    approved requests follow their grant's expiry/revocation."""
    now = now or utcnow()
    n = 0
    for r in db.scalars(select(AccessRequest).where(AccessRequest.status.in_(("pending", "approved")))).all():
        new = None
        if r.status == "pending" and r.respond_by <= now:
            new = "expired"
        elif r.status == "approved" and r.grant_id:
            state = passports.grant_state(db.get(ShareGrant, r.grant_id), now)
            if state != "active":
                new = state
        if new:
            r.status = new
            audit(db, actor_user_id=None, action=f"access_request.{new}", entity_type="access_request",
                  entity_id=r.id, merchant_id=r.merchant_id, meta={"institution_id": r.institution_id})
            n += 1
    db.flush()
    return n


def own_request(db: Session, merchant_id: int, request_id: int) -> AccessRequest:
    r = db.get(AccessRequest, request_id)
    if r is None or r.merchant_id != merchant_id:
        raise NotFound("Request not found")
    return r


def approve(db: Session, *, actor: User, request_id: int, scope_items: list[str] | None) -> AccessRequest:
    sweep(db)
    r = own_request(db, actor.merchant_id, request_id)
    if r.status != "pending":
        raise Conflict(f"This request is already {r.status}")
    requested = reports.parse_scope(r.scope)
    items = requested if scope_items is None else scope_items
    if any(i not in requested for i in items):
        raise ValidationFailed("You can share less than requested, but not more", code="scope_widened")
    scope = reports.encode_scope(items)
    _get_verified_institution(db, r.institution_id)
    a = today()
    df, dt = default_window(a)
    snap = passports.create_snapshot(db, actor_user_id=actor.id, merchant_id=r.merchant_id, period_from=df,
                                     period_to=dt, as_of=a)
    grant = passports.create_grant(db, actor_user_id=actor.id, merchant_id=r.merchant_id, snapshot_id=snap.id,
                                   institution_id=r.institution_id, purpose=r.purpose,
                                   expires_at=utcnow() + timedelta(days=r.duration_days), scope=scope)
    r.status, r.decided_at, r.decided_by_user_id = "approved", utcnow(), actor.id
    r.snapshot_id, r.grant_id = snap.id, grant.id
    audit(db, actor_user_id=actor.id, action="access_request.approved", entity_type="access_request",
          entity_id=r.id, merchant_id=r.merchant_id,
          meta={"institution_id": r.institution_id, "scope": scope, "grant_id": grant.id, "snapshot_id": snap.id})
    db.flush()
    return r


def decline(db: Session, *, actor: User, request_id: int, note: str | None) -> AccessRequest:
    sweep(db)
    r = own_request(db, actor.merchant_id, request_id)
    if r.status != "pending":
        raise Conflict(f"This request is already {r.status}")
    r.status, r.decided_at, r.decided_by_user_id = "declined", utcnow(), actor.id
    r.decision_note = (note or "").strip()[:300] or None
    audit(db, actor_user_id=actor.id, action="access_request.declined", entity_type="access_request",
          entity_id=r.id, merchant_id=r.merchant_id, meta={"institution_id": r.institution_id})
    db.flush()
    return r


def revoke(db: Session, *, actor: User, request_id: int) -> AccessRequest:
    sweep(db)
    r = own_request(db, actor.merchant_id, request_id)
    if r.status != "approved" or not r.grant_id:
        raise Conflict(f"Only an active approval can be revoked (this one is {r.status})")
    passports.revoke_grant(db, actor_user_id=actor.id, merchant_id=actor.merchant_id, grant_id=r.grant_id)
    r.status = "revoked"
    audit(db, actor_user_id=actor.id, action="access_request.revoked", entity_type="access_request",
          entity_id=r.id, merchant_id=r.merchant_id, meta={"institution_id": r.institution_id})
    db.flush()
    return r


def partner_report(db: Session, *, actor: User, request_id: int, export: bool = False) -> tuple[dict, AccessRequest]:
    """The only partner path to a report. Denials are audited and expose no report content."""
    sweep(db)
    r = db.get(AccessRequest, request_id)
    if r is None or r.institution_id != actor.institution_id:
        audit(db, actor_user_id=actor.id, action="institution.access_denied", entity_type="access_request",
              entity_id=request_id, meta={"reason": "not_found_or_other_partner"})
        raise NotFound("Request not found")
    if r.status != "approved":
        audit(db, actor_user_id=actor.id, action="institution.access_denied", entity_type="access_request",
              entity_id=r.id, merchant_id=r.merchant_id, meta={"reason": r.status})
        raise Forbidden(f"No report: this request is {r.status}", code=f"request_{r.status}")
    snap, grant = passports.institution_view(db, actor_user_id=actor.id, institution_id=actor.institution_id,
                                             snapshot_id=r.snapshot_id)
    if export:
        audit(db, actor_user_id=actor.id, action="institution.report_exported", entity_type="access_request",
              entity_id=r.id, merchant_id=r.merchant_id, meta={"grant_id": grant.id})
    return reports.build(snap, grant), r


def request_out(db: Session, r: AccessRequest, *, for_partner: bool) -> dict:
    inst = db.get(Institution, r.institution_id)
    m = db.get(Merchant, r.merchant_id)
    grant = db.get(ShareGrant, r.grant_id) if r.grant_id else None
    out = {
        "id": r.id, "status": r.status, "purpose": r.purpose,
        "scope": [{"item": i, "label": reports.SCOPE_LABELS[i]} for i in reports.parse_scope(r.scope)],
        "approved_scope": ([{"item": i, "label": reports.SCOPE_LABELS[i]} for i in reports.parse_scope(grant.scope)]
                           if grant else None),
        "duration_days": r.duration_days, "created_at": r.created_at.isoformat(),
        "respond_by": r.respond_by.isoformat(),
        "decided_at": r.decided_at.isoformat() if r.decided_at else None,
        "access_expires_at": grant.expires_at.isoformat() if grant else None,
        "institution": {"id": inst.id, "name": inst.name, "kind": inst.kind, "verified": inst.verified,
                        "simulated": inst.simulated},
        "applicant_ref": m.public_ref,
        "revocation_note": "Revoking stops future access. It cannot recall copies the partner already downloaded.",
    }
    if for_partner:
        out["report_available"] = r.status == "approved"
        if r.status == "approved":
            out["applicant_display_name"] = m.display_name
            snap = db.get(AssessmentSnapshot, r.snapshot_id)
            out["snapshot"] = reports.summary_fields(snap, grant)
    else:
        out["decision_note"] = r.decision_note
    return out
