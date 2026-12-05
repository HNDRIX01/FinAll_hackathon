"""Passport snapshots, sharing grants and the institution portal."""

from __future__ import annotations

import html
import json
from datetime import date, timedelta

from fastapi import APIRouter, Depends
from fastapi.responses import HTMLResponse
from pydantic import Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.base import InModel
from app.api.serializers import grant_out, snapshot_summary
from app.core.audit import audit
from app.core.database import get_db
from app.core.deps import Actor, require_institution, require_merchant
from app.core.errors import DomainError
from app.core.money import format_tnd
from app.core.time import today, utcnow
from app.models import AssessmentSnapshot, Institution, Merchant, ShareGrant
from app.services.access import reports
from app.services.ingestion.importer import default_window
from app.services.passports import service

router = APIRouter()


class AssessmentIn(InModel):
    period_from: date | None = None
    period_to: date | None = None
    as_of: date | None = None


@router.post("/assessments", status_code=201)
def create_assessment(body: AssessmentIn, actor: Actor = Depends(require_merchant),
                      db: Session = Depends(get_db)) -> dict:
    a = body.as_of or today()
    df, dt = default_window(a)
    snap = service.create_snapshot(db, actor_user_id=actor.id, merchant_id=actor.merchant_id,
                                   period_from=body.period_from or df, period_to=body.period_to or dt, as_of=a)
    db.commit()
    return {**snapshot_summary(snap), "payload": snap.payload}


@router.get("/assessments")
def list_assessments(actor: Actor = Depends(require_merchant), db: Session = Depends(get_db)) -> list[dict]:
    snaps = db.scalars(select(AssessmentSnapshot).where(AssessmentSnapshot.merchant_id == actor.merchant_id)
                       .order_by(AssessmentSnapshot.version.desc())).all()
    return [snapshot_summary(s) for s in snaps]


@router.get("/assessments/{snapshot_id}")
def get_assessment(snapshot_id: int, actor: Actor = Depends(require_merchant), db: Session = Depends(get_db)) -> dict:
    snap = service.get_own_snapshot(db, actor.merchant_id, snapshot_id)
    return {**snapshot_summary(snap), "payload": snap.payload}


@router.get("/assessments/{snapshot_id}/report.html", response_class=HTMLResponse)
def assessment_report(snapshot_id: int, actor: Actor = Depends(require_merchant), db: Session = Depends(get_db)):
    snap = service.get_own_snapshot(db, actor.merchant_id, snapshot_id)
    return HTMLResponse(render_report(snap))


class ShareIn(InModel):
    institution_id: int
    purpose: str = Field(min_length=3, max_length=300)
    expires_in_days: int = Field(30, ge=1, le=service.MAX_GRANT_DAYS)
    # Phase 2: what the partner may see (score, evidence_confidence, history_summary, obligations).
    # Omitted = all items, the Phase 1 behaviour.
    scope_items: list[str] | None = None


@router.post("/assessments/{snapshot_id}/shares", status_code=201)
def share(snapshot_id: int, body: ShareIn, actor: Actor = Depends(require_merchant), db: Session = Depends(get_db)):
    g = service.create_grant(db, actor_user_id=actor.id, merchant_id=actor.merchant_id, snapshot_id=snapshot_id,
                             institution_id=body.institution_id, purpose=body.purpose,
                             expires_at=utcnow() + timedelta(days=body.expires_in_days),
                             scope=reports.encode_scope(body.scope_items) if body.scope_items is not None else None)
    db.commit()
    return grant_out(g, db.get(Institution, g.institution_id).name)


@router.get("/shares")
def list_shares(actor: Actor = Depends(require_merchant), db: Session = Depends(get_db)) -> list[dict]:
    grants = db.scalars(select(ShareGrant).where(ShareGrant.merchant_id == actor.merchant_id)
                        .order_by(ShareGrant.id.desc())).all()
    names = {i.id: i.name for i in db.scalars(select(Institution)).all()}
    return [grant_out(g, names.get(g.institution_id)) for g in grants]


@router.delete("/shares/{grant_id}")
def revoke_share(grant_id: int, actor: Actor = Depends(require_merchant), db: Session = Depends(get_db)) -> dict:
    g = service.revoke_grant(db, actor_user_id=actor.id, merchant_id=actor.merchant_id, grant_id=grant_id)
    db.commit()
    return grant_out(g)


@router.get("/institutions")
def institutions(actor: Actor = Depends(require_merchant), db: Session = Depends(get_db)) -> list[dict]:
    return [{"id": i.id, "name": i.name, "kind": i.kind, "simulated": i.simulated, "verified": i.verified}
            for i in db.scalars(select(Institution).order_by(Institution.name)).all()]


# ------------------------------------------------------------------ institution portal
@router.get("/institution/passports")
def institution_passports(actor: Actor = Depends(require_institution), db: Session = Depends(get_db)) -> list[dict]:
    out = []
    for g in service.institution_grants(db, actor.institution_id):
        snap = db.get(AssessmentSnapshot, g.snapshot_id)
        m = db.get(Merchant, snap.merchant_id)
        state = service.grant_state(g)
        item = {"grant": grant_out(g), "state": state, "merchant_ref": m.public_ref}
        if state == "active":
            item["snapshot"] = reports.summary_fields(snap, g)
            item["merchant_display_name"] = m.display_name
        out.append(item)
    return out


@router.get("/institution/passports/{snapshot_id}")
def institution_passport(snapshot_id: int, actor: Actor = Depends(require_institution),
                         db: Session = Depends(get_db)) -> dict:
    try:
        snap, grant = service.institution_view(db, actor_user_id=actor.id, institution_id=actor.institution_id,
                                               snapshot_id=snapshot_id)
    except DomainError:
        db.commit()  # persist the access-denied audit entry
        raise
    db.commit()
    # Phase 2: a consent-scoped partner report, never the raw snapshot payload.
    report = reports.build(snap, grant)
    return {**reports.summary_fields(snap, grant), "report": report, "grant": grant_out(grant),
            "notice": report["notice"]}


@router.get("/institution/passports/{snapshot_id}/report.html", response_class=HTMLResponse)
def institution_report(snapshot_id: int, actor: Actor = Depends(require_institution), db: Session = Depends(get_db)):
    try:
        snap, grant = service.institution_view(db, actor_user_id=actor.id, institution_id=actor.institution_id,
                                               snapshot_id=snapshot_id)
    except DomainError:
        db.commit()
        raise
    audit(db, actor_user_id=actor.id, action="institution.report_exported", entity_type="assessment_snapshot",
          entity_id=snap.id, merchant_id=snap.merchant_id, meta={"grant_id": grant.id})
    db.commit()
    return HTMLResponse(reports.render_html(reports.build(snap, grant)))


# ------------------------------------------------------------------ printable report (owner's own detailed report)
def render_report(snap: AssessmentSnapshot) -> str:
    p = snap.payload
    a = p["analytics"]
    s = a["score"]
    e = a["evidence"]
    esc = html.escape

    def pct(v):
        return "n/a" if v is None else f"{v:.1f}%"

    sub_rows = "".join(
        f"<tr><td>{esc(k)}</td><td>{'Not enough evidence' if v['value'] is None else v['value']}</td>"
        f"<td>{esc(v['explanation'])}</td><td>{esc('; '.join(v['missing']))}</td></tr>"
        for k, v in s["subscores"].items())
    month_rows = "".join(
        f"<tr><td>{m['month']}</td><td>{format_tnd(m['gross_revenue_millimes'])}</td>"
        f"<td>{format_tnd(m['cash_receipts_millimes'])}</td><td>{format_tnd(m['operating_outflows_millimes'])}</td>"
        f"<td>{format_tnd(m['net_operating_cash_flow_millimes'])}</td><td>{m['sales_coverage']}</td></tr>"
        for m in a["monthly"])
    flags = "".join(f"<li>{esc(f['rule_code'])} ({esc(f['severity'])}): {esc(f['explanation'])}</li>"
                    for f in p["review_status"]["open_flags"]) or "<li>None</li>"
    limits = "".join(f"<li>{esc(x)}</li>" for x in p["limitations"])
    score = s["score"] if s["score"] is not None else "Not enough evidence"
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<title>Financial passport v{snap.version} — {esc(p['merchant']['merchant_ref'])}</title>
<style>body{{font-family:system-ui,sans-serif;margin:2rem;color:#111}}table{{border-collapse:collapse;width:100%;margin:1rem 0}}
td,th{{border:1px solid #ccc;padding:4px 8px;font-size:13px;text-align:left}}.sim{{background:#fff3cd;padding:8px;border:1px solid #e0c97f}}</style>
</head><body>
<div class="sim">SYNTHETIC DEMO — simulated partners and app payments; not a credit decision.</div>
<h1>Financial passport — {esc(p['merchant']['display_name'])} ({esc(p['merchant']['merchant_ref'])})</h1>
<p>Sector: {esc(p['merchant']['sector'])} · Period {a['period']['from']} to {a['period']['to']} · Snapshot v{snap.version}
 generated {esc(p['generated_at'])} · SHA-256 {snap.payload_sha256[:16]}…</p>
<h2>Complementary score (score complémentaire): {score}</h2>
<p>Status: <b>{esc(s['status'])}</b> · Policy {esc(s['policy_version'])}</p>
<p>{esc(s['recommendation'])}</p><ul>{''.join(f'<li>{esc(r)}</li>' for r in s['reasons'])}</ul>
<table><tr><th>Dimension</th><th>Subscore</th><th>Explanation</th><th>Missing</th></tr>{sub_rows}</table>
<h2>Evidence reliability (fiabilité des justificatifs)</h2>
<p>Weighted evidence confidence — income {pct(e['income']['weighted_evidence_confidence'])}, expenses
 {pct(e['expenses']['weighted_evidence_confidence'])}. Verified coverage — income {pct(e['income']['verified_coverage_pct'])},
 expenses {pct(e['expenses']['verified_coverage_pct'])}, overall {pct(e['overall']['verified_coverage_pct'])}.</p>
<h2>Monthly history (encaissements / décaissements)</h2>
<table><tr><th>Month</th><th>Gross revenue</th><th>Cash receipts</th><th>Operating outflows</th><th>Net cash flow</th><th>Sales coverage</th></tr>{month_rows}</table>
<h2>Open review flags</h2><ul>{flags}</ul>
<h2>Limitations</h2><ul>{limits}</ul>
<details><summary>Raw snapshot JSON</summary><pre>{esc(json.dumps(p, indent=1)[:200000])}</pre></details>
</body></html>"""
