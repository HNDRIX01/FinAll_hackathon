"""Canonical history, evidence, review queue, coverage declarations and analytics."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query
from pydantic import Field
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.api.base import InModel
from app.api.serializers import event_out, evidence_out, flag_out
from app.core.audit import audit
from app.core.database import get_db
from app.core.deps import Actor, require_merchant, require_merchant_or_reviewer
from app.core.errors import NotFound, ValidationFailed
from app.core.time import today, utcnow
from app.models import (
    CanonicalEvent,
    CoveragePeriod,
    EventEvidence,
    Evidence,
    Merchant,
    RecurringObligation,
    ReviewFlag,
)
from app.services.analytics.loader import analytics_for
from app.services.evidence import review as review_service
from app.services.ingestion.importer import default_window

router = APIRouter()


def _best_sources(db: Session, event_ids: list[int]) -> dict[int, tuple[str, str]]:
    if not event_ids:
        return {}
    rows = db.execute(
        select(EventEvidence.event_id, Evidence.source_kind, Evidence.tier_code, Evidence.adjusted_confidence)
        .join(Evidence, Evidence.id == EventEvidence.evidence_id)
        .where(EventEvidence.event_id.in_(event_ids), Evidence.review_status == "accepted",
               EventEvidence.role.in_(("primary", "corroborating")))).all()
    best: dict[int, tuple[int, str, str]] = {}
    for eid, kind, tier, conf in rows:
        c = conf if conf is not None else -1
        if eid not in best or c > best[eid][0]:
            best[eid] = (c, kind, tier)
    return {k: (v[1], v[2]) for k, v in best.items()}


@router.get("/transactions")
def transactions(
    state: str | None = None, kind: str | None = None, source_kind: str | None = None,
    date_from: date | None = Query(None, alias="from"), date_to: date | None = Query(None, alias="to"),
    limit: int = Query(100, ge=1, le=1000), offset: int = Query(0, ge=0),
    actor: Actor = Depends(require_merchant), db: Session = Depends(get_db),
) -> dict:
    return query_transactions(db, actor.merchant_id, state=state, kind=kind, source_kind=source_kind,
                              date_from=date_from, date_to=date_to, limit=limit, offset=offset)


def query_transactions(db: Session, merchant_id: int, *, state: str | None = None, kind: str | None = None,
                       source_kind: str | None = None, date_from: date | None = None, date_to: date | None = None,
                       limit: int = 100, offset: int = 0) -> dict:
    """Shared by the owner's own history and the case-bound analyst drill-down."""
    q = select(CanonicalEvent).where(CanonicalEvent.merchant_id == merchant_id)
    if state:
        q = q.where(CanonicalEvent.canonical_state == state)
    if kind:
        q = q.where(CanonicalEvent.kind == kind)
    if date_from:
        q = q.where(CanonicalEvent.event_date >= date_from)
    if date_to:
        q = q.where(CanonicalEvent.event_date <= date_to)
    if source_kind:
        q = q.where(CanonicalEvent.id.in_(
            select(EventEvidence.event_id).join(Evidence, Evidence.id == EventEvidence.evidence_id)
            .where(Evidence.source_kind == source_kind)))
    total = db.scalar(select(func.count()).select_from(q.subquery()))
    events = db.scalars(q.order_by(CanonicalEvent.event_date.desc(), CanonicalEvent.id.desc())
                        .offset(offset).limit(limit)).all()
    best = _best_sources(db, [e.id for e in events])
    return {"total": total, "items": [event_out(e, best.get(e.id)) for e in events]}


@router.get("/transactions/{event_id}")
def transaction_detail(event_id: int, actor: Actor = Depends(require_merchant), db: Session = Depends(get_db)) -> dict:
    e = db.get(CanonicalEvent, event_id)
    if e is None or e.merchant_id != actor.merchant_id:
        raise NotFound("Transaction not found")
    links = db.execute(select(Evidence, EventEvidence.role).join(EventEvidence, EventEvidence.evidence_id == Evidence.id)
                       .where(EventEvidence.event_id == e.id)).all()
    return {**event_out(e, _best_sources(db, [e.id]).get(e.id)),
            "evidence": [evidence_out(ev, role) for ev, role in links]}


@router.get("/evidence/{evidence_id}")
def evidence_detail(evidence_id: int, merchant_id: int | None = None,
                    actor: Actor = Depends(require_merchant_or_reviewer), db: Session = Depends(get_db)) -> dict:
    ev = db.get(Evidence, evidence_id)
    if ev is None or (actor.role == "merchant" and ev.merchant_id != actor.merchant_id):
        raise NotFound("Evidence not found")
    events = db.execute(select(EventEvidence.event_id, EventEvidence.role)
                        .where(EventEvidence.evidence_id == ev.id)).all()
    return {**evidence_out(ev), "events": [{"event_id": eid, "role": role} for eid, role in events]}


@router.get("/reviews")
def reviews(status: str | None = "open", merchant_id: int | None = None,
            actor: Actor = Depends(require_merchant_or_reviewer), db: Session = Depends(get_db)) -> list[dict]:
    q = select(ReviewFlag)
    if actor.role == "merchant":
        q = q.where(ReviewFlag.merchant_id == actor.merchant_id)
    elif merchant_id:
        q = q.where(ReviewFlag.merchant_id == merchant_id)
    if status and status != "all":
        q = q.where(ReviewFlag.status == status)
    flags = db.scalars(q.order_by(ReviewFlag.id.desc()).limit(500)).all()
    out = []
    for f in flags:
        item = flag_out(f)
        evs = review_service.affected_events(db, f)
        item["events"] = [event_out(e) for e in evs[:20]]
        if f.evidence_ids:
            item["evidence"] = [evidence_out(e) for e in db.scalars(
                select(Evidence).where(Evidence.id.in_(f.evidence_ids))).all()]
        out.append(item)
    return out


class ResolveIn(InModel):
    action: str
    reason: str = Field(min_length=3, max_length=500)


@router.post("/reviews/{flag_id}/resolve")
def resolve_review(flag_id: int, body: ResolveIn, actor: Actor = Depends(require_merchant_or_reviewer),
                   db: Session = Depends(get_db)) -> dict:
    flag = review_service.get_flag(db, flag_id, merchant_id=actor.merchant_id if actor.role == "merchant" else None)
    review_service.resolve(db, actor_user_id=actor.id, actor_role=actor.role, flag=flag, action=body.action,
                           reason=body.reason)
    db.commit()
    return flag_out(flag)


# ------------------------------------------------------------------ coverage / completeness review
class ScopeCoverage(InModel):
    date_from: date
    date_to: date
    complete: bool


class RecurringIn(InModel):
    label: str = Field(min_length=2, max_length=120)
    category: str = Field(pattern="^(rent|loan_installment|household|utilities|other)$")
    monthly_amount_millimes: int = Field(gt=0, le=100_000_000)
    start_date: date
    end_date: date | None = None
    included_in_recorded_outflows: bool = False


class CoverageIn(InModel):
    sales: ScopeCoverage | None = None
    expenses: ScopeCoverage | None = None
    obligations: ScopeCoverage | None = None
    expenses_complete_reviewed: bool
    obligations_complete_reviewed: bool
    recurring_obligations: list[RecurringIn] = []
    note: str = Field("", max_length=500)


@router.put("/profile/coverage")
def put_coverage(body: CoverageIn, actor: Actor = Depends(require_merchant), db: Session = Depends(get_db)) -> dict:
    m = db.get(Merchant, actor.merchant_id)
    db.execute(delete(CoveragePeriod).where(CoveragePeriod.merchant_id == m.id,
                                            CoveragePeriod.level == "merchant_review"))
    for scope in ("sales", "expenses", "obligations"):
        sc: ScopeCoverage | None = getattr(body, scope)
        if sc is None:
            continue
        if sc.date_from > sc.date_to or sc.date_to > today():
            raise ValidationFailed(f"{scope}: invalid coverage dates")
        db.add(CoveragePeriod(merchant_id=m.id, scope=scope, level="merchant_review",
                              source_label="Merchant completeness review", date_from=sc.date_from,
                              date_to=sc.date_to, completeness="complete" if sc.complete else "partial",
                              basis="Merchant declares the listed sources cover all records for this scope and period "
                                    "(self-declared; shown to institutions as a declaration)",
                              reviewed_by_user_id=actor.id))
    db.execute(delete(RecurringObligation).where(RecurringObligation.merchant_id == m.id))
    for r in body.recurring_obligations:
        db.add(RecurringObligation(merchant_id=m.id, label=r.label, category=r.category,
                                   monthly_amount_millimes=r.monthly_amount_millimes, start_date=r.start_date,
                                   end_date=r.end_date, included_in_recorded_outflows=r.included_in_recorded_outflows))
    m.expenses_complete_reviewed = body.expenses_complete_reviewed
    m.obligations_complete_reviewed = body.obligations_complete_reviewed
    m.completeness_reviewed_at = utcnow()
    m.completeness_note = body.note
    audit(db, actor_user_id=actor.id, action="profile.coverage_reviewed", entity_type="merchant", entity_id=m.id,
          merchant_id=m.id, meta={"recurring": len(body.recurring_obligations),
                                  "expenses_complete": body.expenses_complete_reviewed,
                                  "obligations_complete": body.obligations_complete_reviewed})
    db.commit()
    return get_coverage(actor, db)


@router.get("/profile/coverage")
def get_coverage(actor: Actor = Depends(require_merchant), db: Session = Depends(get_db)) -> dict:
    return coverage_for(db, actor.merchant_id)


def coverage_for(db: Session, merchant_id: int) -> dict:
    m = db.get(Merchant, merchant_id)
    cov =db.scalars(select(CoveragePeriod).where(CoveragePeriod.merchant_id == m.id)
                     .order_by(CoveragePeriod.level, CoveragePeriod.scope)).all()
    rec = db.scalars(select(RecurringObligation).where(RecurringObligation.merchant_id == m.id)).all()
    return {
        "expenses_complete_reviewed": m.expenses_complete_reviewed,
        "obligations_complete_reviewed": m.obligations_complete_reviewed,
        "completeness_reviewed_at": m.completeness_reviewed_at.isoformat() if m.completeness_reviewed_at else None,
        "note": m.completeness_note,
        "coverage": [{"scope": c.scope, "level": c.level, "source_label": c.source_label,
                      "date_from": c.date_from.isoformat(), "date_to": c.date_to.isoformat(),
                      "completeness": c.completeness, "basis": c.basis} for c in cov],
        "recurring_obligations": [{"label": r.label, "category": r.category,
                                   "monthly_amount_millimes": r.monthly_amount_millimes,
                                   "start_date": r.start_date.isoformat(),
                                   "end_date": r.end_date.isoformat() if r.end_date else None,
                                   "included_in_recorded_outflows": r.included_in_recorded_outflows} for r in rec],
    }


@router.get("/analytics")
def analytics(date_from: date | None = Query(None, alias="from"), date_to: date | None = Query(None, alias="to"),
              as_of: date | None = None, actor: Actor = Depends(require_merchant),
              db: Session = Depends(get_db)) -> dict:
    a = as_of or today()
    df, dt = default_window(a)
    period_from, period_to = date_from or df, date_to or dt
    if period_from > period_to:
        raise ValidationFailed("from must precede to")
    return analytics_for(db, actor.merchant_id, period_from, period_to, a)
