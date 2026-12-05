"""Immutable passport snapshots and institution share grants.

A snapshot is computed once and stored with a SHA-256 of its canonical JSON. New
imports create new snapshots; old ones are never modified. Institutions only see
snapshots with an active (unrevoked, unexpired) grant. Revocation stops future
access; copies an institution already downloaded may persist (disclosed in the UI)."""

from __future__ import annotations

import hashlib
import json
from datetime import date, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.audit import audit
from app.core.errors import Conflict, Forbidden, NotFound, ValidationFailed
from app.core.time import utcnow
from app.models import (
    AssessmentSnapshot,
    CanonicalEvent,
    Evidence,
    Institution,
    Merchant,
    ReviewFlag,
    ShareGrant,
)
from app.services.analytics.loader import analytics_for
from app.services.analytics.policy import SCORE_POLICY_VERSION
from app.services.evidence.policy import POLICY_VERSION, TIERS

MAX_GRANT_DAYS = 180


def _canonical_json(payload: dict) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)


def create_snapshot(db: Session, *, actor_user_id: int, merchant_id: int, period_from: date, period_to: date,
                    as_of: date) -> AssessmentSnapshot:
    if period_from > period_to:
        raise ValidationFailed("period_from must precede period_to")
    merchant = db.get(Merchant, merchant_id)
    analytics = analytics_for(db, merchant_id, period_from, period_to, as_of)
    events = db.scalars(select(CanonicalEvent).where(CanonicalEvent.merchant_id == merchant_id)).all()
    excluded = [e for e in events if e.canonical_state != "accepted"]
    flags = db.scalars(select(ReviewFlag).where(ReviewFlag.merchant_id == merchant_id)).all()
    evidence_count = db.scalar(select(func.count(Evidence.id)).where(Evidence.merchant_id == merchant_id,
                                                                      Evidence.review_status == "accepted"))
    simulated = any(e.simulated for e in events)
    version = (db.scalar(select(func.max(AssessmentSnapshot.version))
                         .where(AssessmentSnapshot.merchant_id == merchant_id)) or 0) + 1
    payload = {
        "product": "Inclusion financial passport (working name; formerly BASMA)",
        "snapshot_version": version,
        "merchant": {"merchant_ref": merchant.public_ref, "display_name": merchant.display_name,
                     "sector": merchant.sector, "seasonal_profile": merchant.is_seasonal,
                     "synthetic_demo_profile": merchant.simulated},
        "generated_at": utcnow().isoformat(timespec="seconds") + "Z",
        "policies": {"score": SCORE_POLICY_VERSION, "evidence_confidence": POLICY_VERSION,
                     "evidence_tiers": {k: v["base"] for k, v in TIERS.items()}},
        "analytics": analytics,
        "exclusions": {
            "events_not_accepted": len(excluded),
            "by_state": _count(e.canonical_state for e in excluded),
            "note": "Quarantined, pending, duplicate and rejected records are excluded from indicators "
                    "and remain visible to the merchant.",
        },
        "review_status": {
            "open_flags": [{"id": f.id, "rule_code": f.rule_code, "severity": f.severity,
                            "explanation": f.explanation} for f in flags if f.status == "open"],
            "resolved_flags": sum(1 for f in flags if f.status != "open"),
        },
        "evidence_lineage": {"accepted_evidence_records": evidence_count,
                             "canonical_events": len(events),
                             "access": "Original documents are not embedded; only source summaries are shared."},
        "labels": {"contains_simulated_data": simulated,
                   "simulated_sources": "Native app payments and partner connectors are SIMULATED in this demo."},
        "limitations": [
            "Confidence percentages are heuristic source-quality values, not measured accuracy or default probability.",
            "Verified coverage covers recorded amounts only, not total lifetime activity.",
            "Score weights and thresholds are provisional and uncalibrated; no validated accuracy is claimed.",
            "The institution keeps the financing decision; no approval, denial or loan amount is recommended.",
        ],
    }
    body = _canonical_json(payload)
    snap = AssessmentSnapshot(merchant_id=merchant_id, version=version, period_from=period_from, period_to=period_to,
                              policy_version=SCORE_POLICY_VERSION, score_status=analytics["score"]["status"],
                              score=analytics["score"]["score"], payload=json.loads(body),
                              payload_sha256=hashlib.sha256(body.encode()).hexdigest(),
                              created_by_user_id=actor_user_id)
    db.add(snap)
    db.flush()
    audit(db, actor_user_id=actor_user_id, action="passport.snapshot_created", entity_type="assessment_snapshot",
          entity_id=snap.id, merchant_id=merchant_id,
          meta={"version": version, "status": snap.score_status, "sha256": snap.payload_sha256})
    return snap


def _count(items) -> dict:
    out: dict[str, int] = {}
    for i in items:
        out[i] = out.get(i, 0) + 1
    return out


def get_own_snapshot(db: Session, merchant_id: int, snapshot_id: int) -> AssessmentSnapshot:
    snap = db.get(AssessmentSnapshot, snapshot_id)
    if snap is None or snap.merchant_id != merchant_id:
        raise NotFound("Assessment not found")
    return snap


def grant_state(grant: ShareGrant, now: datetime | None = None) -> str:
    now = now or utcnow()
    if grant.revoked_at is not None:
        return "revoked"
    if grant.expires_at <= now:
        return "expired"
    return "active"


def create_grant(db: Session, *, actor_user_id: int, merchant_id: int, snapshot_id: int, institution_id: int,
                 purpose: str, expires_at: datetime, scope: str | None = None) -> ShareGrant:
    snap = get_own_snapshot(db, merchant_id, snapshot_id)
    inst = db.get(Institution, institution_id)
    if inst is None:
        raise NotFound("Institution not found")
    if not inst.verified:
        raise Forbidden("Only verified partners can receive assessments", code="partner_not_verified")
    now = utcnow()
    if expires_at <= now:
        raise ValidationFailed("expires_at must be in the future")
    if (expires_at - now).days > MAX_GRANT_DAYS:
        raise ValidationFailed(f"Grants are limited to {MAX_GRANT_DAYS} days")
    if not purpose.strip():
        raise ValidationFailed("purpose is required")
    grant = ShareGrant(merchant_id=merchant_id, institution_id=inst.id, snapshot_id=snap.id, purpose=purpose.strip(),
                       expires_at=expires_at, created_by_user_id=actor_user_id)
    if scope:  # Phase 2: allowlisted scope items; legacy grants keep the full-snapshot scope value
        grant.scope = scope
    db.add(grant)
    db.flush()
    audit(db, actor_user_id=actor_user_id, action="share.granted", entity_type="share_grant", entity_id=grant.id,
          merchant_id=merchant_id, meta={"institution_id": inst.id, "snapshot_id": snap.id,
                                         "expires_at": expires_at.isoformat(), "scope": grant.scope})
    return grant


def revoke_grant(db: Session, *, actor_user_id: int, merchant_id: int, grant_id: int) -> ShareGrant:
    grant = db.get(ShareGrant, grant_id)
    if grant is None or grant.merchant_id != merchant_id:
        raise NotFound("Share not found")
    if grant.revoked_at is not None:
        raise Conflict("Share already revoked")
    grant.revoked_at = utcnow()
    audit(db, actor_user_id=actor_user_id, action="share.revoked", entity_type="share_grant", entity_id=grant.id,
          merchant_id=merchant_id)
    return grant


def institution_grants(db: Session, institution_id: int) -> list[ShareGrant]:
    return list(db.scalars(select(ShareGrant).where(ShareGrant.institution_id == institution_id)
                           .order_by(ShareGrant.created_at.desc())).all())


def institution_view(db: Session, *, actor_user_id: int, institution_id: int, snapshot_id: int) -> tuple[
        AssessmentSnapshot, ShareGrant]:
    """Return the snapshot only through an active grant to this institution."""
    grants = db.scalars(select(ShareGrant).where(ShareGrant.institution_id == institution_id,
                                                 ShareGrant.snapshot_id == snapshot_id)).all()
    if not grants:
        audit(db, actor_user_id=actor_user_id, action="institution.access_denied", entity_type="assessment_snapshot",
              entity_id=snapshot_id, meta={"reason": "no_grant"})
        raise NotFound("Passport not found or not shared with this institution")
    active = [g for g in grants if grant_state(g) == "active"]
    if not active:
        state = grant_state(sorted(grants, key=lambda g: g.created_at)[-1])
        audit(db, actor_user_id=actor_user_id, action="institution.access_denied", entity_type="assessment_snapshot",
              entity_id=snapshot_id, meta={"reason": state})
        raise Forbidden(f"Access to this passport is {state}", code=f"grant_{state}")
    snap = db.get(AssessmentSnapshot, snapshot_id)
    audit(db, actor_user_id=actor_user_id, action="institution.passport_viewed", entity_type="assessment_snapshot",
          entity_id=snapshot_id, merchant_id=snap.merchant_id, meta={"grant_id": active[0].id})
    return snap, active[0]
