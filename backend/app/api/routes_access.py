"""Phase 2 presentation tiers and access boundaries (PHASE_2.md section 2).

* /progress/summary           ordinary user: allowlisted plain-language summary.
* /consent/requests           ordinary user: approve / decline / revoke partner requests.
* /institution/access-requests verified partner: request a named applicant; read only after consent.
* /analyst/*                  analyst: purpose-bound, time-limited access cases; full Phase 1 dashboard.

Every check is enforced here in the backend (role + ownership + purpose + grant scope/expiry),
not by hiding UI. Denials that are audited are committed before the error is returned."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query
from fastapi.responses import HTMLResponse
from pydantic import Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.base import InModel
from app.api.routes_records import coverage_for, query_transactions
from app.api.serializers import batch_out, flag_out, grant_out, snapshot_summary
from app.core.database import get_db
from app.core.deps import Actor, require_analyst, require_institution, require_merchant
from app.core.errors import DomainError, ValidationFailed
from app.core.time import today
from app.models import (
    AccessRequest,
    AnalystAccessCase,
    AssessmentSnapshot,
    ImportBatch,
    Institution,
    ReviewFlag,
    ShareGrant,
)
from app.services.access import analyst, reports, requests, summary
from app.services.analytics.loader import analytics_for
from app.services.ingestion.importer import default_window

router = APIRouter()


# ------------------------------------------------------------------ ordinary user
@router.get("/progress/summary")
def progress_summary(actor: Actor = Depends(require_merchant), db: Session = Depends(get_db)) -> dict:
    return summary.build(db, actor.merchant_id, today()).model_dump()


@router.get("/consent/requests")
def my_requests(actor: Actor = Depends(require_merchant), db: Session = Depends(get_db)) -> list[dict]:
    requests.sweep(db)
    rows = db.scalars(select(AccessRequest).where(AccessRequest.merchant_id == actor.merchant_id)
                      .order_by(AccessRequest.id.desc())).all()
    out = [requests.request_out(db, r, for_partner=False) for r in rows]
    db.commit()
    return out


class ApproveIn(InModel):
    scope_items: list[str] | None = None  # may narrow the requested scope, never widen it


@router.post("/consent/requests/{request_id}/approve")
def approve(request_id: int, body: ApproveIn, actor: Actor = Depends(require_merchant),
            db: Session = Depends(get_db)) -> dict:
    r = requests.approve(db, actor=actor.user, request_id=request_id, scope_items=body.scope_items)
    db.commit()
    return requests.request_out(db, r, for_partner=False)


class DeclineIn(InModel):
    note: str | None = Field(None, max_length=300)


@router.post("/consent/requests/{request_id}/decline")
def decline(request_id: int, body: DeclineIn, actor: Actor = Depends(require_merchant),
            db: Session = Depends(get_db)) -> dict:
    r = requests.decline(db, actor=actor.user, request_id=request_id, note=body.note)
    db.commit()
    return requests.request_out(db, r, for_partner=False)


@router.post("/consent/requests/{request_id}/revoke")
def revoke(request_id: int, actor: Actor = Depends(require_merchant), db: Session = Depends(get_db)) -> dict:
    r = requests.revoke(db, actor=actor.user, request_id=request_id)
    db.commit()
    return requests.request_out(db, r, for_partner=False)


@router.get("/consent/scope-items")
def scope_items(actor: Actor = Depends(require_merchant)) -> list[dict]:
    return [{"item": i, "label": reports.SCOPE_LABELS[i]} for i in reports.SCOPE_ITEMS]


# ------------------------------------------------------------------ partner institution
class AccessRequestIn(InModel):
    merchant_ref: str = Field(min_length=3, max_length=40)
    purpose: str = Field(min_length=10, max_length=500)
    scope_items: list[str] = Field(min_length=1, max_length=4)
    duration_days: int = Field(30, ge=1, le=requests.MAX_REQUEST_DAYS)


@router.post("/institution/access-requests", status_code=201)
def create_request(body: AccessRequestIn, actor: Actor = Depends(require_institution),
                   db: Session = Depends(get_db)) -> dict:
    r = requests.create(db, actor=actor.user, merchant_ref=body.merchant_ref, purpose=body.purpose,
                        scope_items=body.scope_items, duration_days=body.duration_days)
    db.commit()
    return requests.request_out(db, r, for_partner=True)


@router.get("/institution/access-requests")
def partner_requests(actor: Actor = Depends(require_institution), db: Session = Depends(get_db)) -> list[dict]:
    requests.sweep(db)
    rows = db.scalars(select(AccessRequest).where(AccessRequest.institution_id == actor.institution_id)
                      .order_by(AccessRequest.id.desc())).all()
    out = [requests.request_out(db, r, for_partner=True) for r in rows]
    db.commit()
    return out


@router.get("/institution/me")
def partner_me(actor: Actor = Depends(require_institution), db: Session = Depends(get_db)) -> dict:
    i = db.get(Institution, actor.institution_id)
    return {"id": i.id, "name": i.name, "kind": i.kind, "verified": i.verified, "simulated": i.simulated,
            "scope_items": [{"item": s, "label": reports.SCOPE_LABELS[s]} for s in reports.SCOPE_ITEMS],
            "max_duration_days": requests.MAX_REQUEST_DAYS}


@router.get("/institution/access-requests/{request_id}/report")
def partner_report(request_id: int, actor: Actor = Depends(require_institution),
                   db: Session = Depends(get_db)) -> dict:
    try:
        report, r = requests.partner_report(db, actor=actor.user, request_id=request_id)
    except DomainError:
        db.commit()  # persist the denial audit entry
        raise
    db.commit()
    return {"request": requests.request_out(db, r, for_partner=True), "report": report}


@router.get("/institution/access-requests/{request_id}/report.html", response_class=HTMLResponse)
def partner_report_html(request_id: int, actor: Actor = Depends(require_institution),
                        db: Session = Depends(get_db)):
    try:
        report, _ = requests.partner_report(db, actor=actor.user, request_id=request_id, export=True)
    except DomainError:
        db.commit()
        raise
    db.commit()
    return HTMLResponse(reports.render_html(report))


# ------------------------------------------------------------------ analyst / admin
@router.get("/analyst/purposes")
def purposes(actor: Actor = Depends(require_analyst)) -> dict:
    return {"purposes": [{"code": k, "label": v} for k, v in analyst.PURPOSES.items()],
            "max_hours": analyst.MAX_CASE_HOURS}


class CaseIn(InModel):
    merchant_ref: str = Field(min_length=3, max_length=40)
    purpose_code: str
    justification: str = Field(min_length=10, max_length=500)
    hours: int = Field(2, ge=1, le=analyst.MAX_CASE_HOURS)


@router.post("/analyst/cases", status_code=201)
def open_case(body: CaseIn, actor: Actor = Depends(require_analyst), db: Session = Depends(get_db)) -> dict:
    c = analyst.open_case(db, analyst=actor.user, merchant_ref=body.merchant_ref, purpose_code=body.purpose_code,
                          justification=body.justification, hours=body.hours)
    db.commit()
    return analyst.case_out(db, c)


@router.get("/analyst/cases")
def my_cases(actor: Actor = Depends(require_analyst), db: Session = Depends(get_db)) -> list[dict]:
    rows = db.scalars(select(AnalystAccessCase).where(AnalystAccessCase.analyst_user_id == actor.id)
                      .order_by(AnalystAccessCase.id.desc()).limit(100)).all()
    return [analyst.case_out(db, c) for c in rows]


@router.post("/analyst/cases/{case_id}/close")
def close_case(case_id: int, actor: Actor = Depends(require_analyst), db: Session = Depends(get_db)) -> dict:
    c = analyst.close_case(db, analyst=actor.user, case_id=case_id)
    db.commit()
    return analyst.case_out(db, c)


def _case(db: Session, actor: Actor, case_id: int, action: str) -> AnalystAccessCase:
    try:
        return analyst.active_case(db, analyst=actor.user, case_id=case_id, action=action)
    except DomainError:
        db.commit()
        raise


@router.get("/analyst/cases/{case_id}/dashboard")
def case_dashboard(case_id: int, date_from: date | None = Query(None, alias="from"),
                   date_to: date | None = Query(None, alias="to"), as_of: date | None = None,
                   actor: Actor = Depends(require_analyst), db: Session = Depends(get_db)) -> dict:
    """The complete Phase 1 analytical dashboard (unchanged computation) for one applicant."""
    c = _case(db, actor, case_id, "dashboard_viewed")
    a = as_of or today()
    df, dt = default_window(a)
    pf, pt = date_from or df, date_to or dt
    if pf > pt:
        raise ValidationFailed("from must precede to")
    flags = db.scalars(select(ReviewFlag).where(ReviewFlag.merchant_id == c.merchant_id)
                       .order_by(ReviewFlag.id.desc()).limit(300)).all()
    batches = db.scalars(select(ImportBatch).where(ImportBatch.merchant_id == c.merchant_id)
                         .order_by(ImportBatch.id.desc()).limit(100)).all()
    snaps = db.scalars(select(AssessmentSnapshot).where(AssessmentSnapshot.merchant_id == c.merchant_id)
                       .order_by(AssessmentSnapshot.version.desc())).all()
    grants = db.scalars(select(ShareGrant).where(ShareGrant.merchant_id == c.merchant_id)
                        .order_by(ShareGrant.id.desc())).all()
    names = {i.id: i.name for i in db.scalars(select(Institution)).all()}
    out = {"case": analyst.case_out(db, c),
           "analytics": analytics_for(db, c.merchant_id, pf, pt, a),
           "review_flags": [flag_out(f) for f in flags],
           "imports": [batch_out(b) for b in batches],
           "coverage": coverage_for(db, c.merchant_id),
           "snapshots": [snapshot_summary(s) for s in snaps],
           "grants": [grant_out(g, names.get(g.institution_id)) for g in grants],
           "access_requests": analyst.access_requests_for(db, c.merchant_id),
           "audit_trail": analyst.audit_trail(db, c.merchant_id),
           "notice": "Authorized analyst view for the declared purpose. Read-only; scores cannot be edited."}
    db.commit()
    return out


@router.get("/analyst/cases/{case_id}/transactions")
def case_transactions(case_id: int, state: str | None = None, kind: str | None = None,
                      source_kind: str | None = None, date_from: date | None = Query(None, alias="from"),
                      date_to: date | None = Query(None, alias="to"), limit: int = Query(100, ge=1, le=1000),
                      offset: int = Query(0, ge=0), actor: Actor = Depends(require_analyst),
                      db: Session = Depends(get_db)) -> dict:
    c = _case(db, actor, case_id, "transactions_viewed")
    out = query_transactions(db, c.merchant_id, state=state, kind=kind, source_kind=source_kind,
                             date_from=date_from, date_to=date_to, limit=limit, offset=offset)
    db.commit()
    return out
