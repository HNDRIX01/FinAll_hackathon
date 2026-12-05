"""PHASE_2.md acceptance 7: summary minimization, analyst purpose-bound access, sponsor denial,
partner consent before/after approval, revocation and expiry, cross-user denial, audit, and
unchanged Phase 1 values under the new presentation."""

from __future__ import annotations

import json
from datetime import timedelta

from conftest import INSTITUTION_A, INSTITUTION_B, MERCHANT_A, MERCHANT_B, MERCHANT_C, Api, SessionLocal
from phase2_helpers import ANALYST, INSTITUTION_C, SPONSOR, walk
from sqlalchemy import select

from app.core.security import hash_password
from app.core.time import utcnow
from app.models import AnalystAccessCase, AuditEvent, ShareGrant, User
from scripts.golden_path import run_golden_path

FORBIDDEN_SUMMARY_KEYS = {"score", "score_display", "subscores", "weights", "weighted_evidence_confidence",
                          "verified_coverage_pct", "confidence", "monthly", "rule_code", "open_flags"}


def _assert_minimal(summary: dict) -> None:
    assert set(summary) == {"status", "headline", "explanation", "indicators", "next_step", "notices",
                            "detailed_report_href", "disclaimer"}
    assert 1 <= len(summary["indicators"]) <= 3 and isinstance(summary["next_step"], dict)
    for _, key, value in walk(summary):
        assert key not in FORBIDDEN_SUMMARY_KEYS, key
        if isinstance(value, str):
            assert "%" not in value, value
        assert not isinstance(value, float), (key, value)


def _actions() -> set[str]:
    with SessionLocal() as db:
        return set(db.scalars(select(AuditEvent.action)).all())


def test_summary_is_minimal_and_presentation_does_not_change_phase1_values(client):
    log = run_golden_path(client=client)  # full Phase 1 history for Boutique Yasmine (unchanged policy)
    a = Api(client, MERCHANT_A)
    s = a.get("/api/v1/progress/summary").json()
    _assert_minimal(s)
    assert s["indicators"][0]["key"] == "history_months"

    # Owner self-access (secondary flow) and the analyst view return the same unchanged Phase 1 numbers.
    own = a.get("/api/v1/analytics").json()
    an = Api(client, ANALYST)
    case = an.post("/api/v1/analyst/cases", {"merchant_ref": "MRC-A-1001", "purpose_code": "user_support_request",
                                             "justification": "Ticket DEMO-42: user asked for help"}).json()
    dash = an.get(f"/api/v1/analyst/cases/{case['id']}/dashboard").json()
    assert dash["analytics"]["score"] == own["score"]
    assert dash["analytics"]["evidence"] == own["evidence"]
    assert own["score"]["status"] == "complete" and own["score"]["score"] == log["6_analytics"]["score"]
    assert s["status"] == "ready"  # complete Phase 1 status shown in plain language, with no number

    for email in (MERCHANT_C, "farmer.d@demo.inclusion.test", MERCHANT_B):
        _assert_minimal(Api(client, email).get("/api/v1/progress/summary").json())
    empty = Api(client, MERCHANT_B).get("/api/v1/progress/summary").json()
    assert empty["status"] == "getting_started" and empty["next_step"]["action"] == "upload_record"


def test_user_self_access_to_records_remains(client):
    a = Api(client, MERCHANT_A)
    for path in ("/api/v1/analytics", "/api/v1/assessments", "/api/v1/transactions", "/api/v1/reviews",
                 "/api/v1/profile/coverage", "/api/v1/imports", "/api/v1/shares"):
        assert a.get(path).status_code == 200, path
    snap = a.post("/api/v1/assessments", {}).json()
    assert a.get(f"/api/v1/assessments/{snap['id']}/report.html").status_code == 200


def test_analyst_access_requires_active_purpose_bound_case(client):
    an = Api(client, ANALYST)
    assert an.get("/api/v1/analyst/cases/1/dashboard").status_code == 404
    bad = an.post("/api/v1/analyst/cases", {"merchant_ref": "MRC-A-1001", "purpose_code": "curiosity",
                                            "justification": "just looking around"})
    assert bad.status_code == 422
    too_long = an.post("/api/v1/analyst/cases", {"merchant_ref": "MRC-A-1001", "purpose_code": "compliance_audit",
                                                 "justification": "Quarterly audit sample", "hours": 24})
    assert too_long.status_code == 422
    case = an.post("/api/v1/analyst/cases", {"merchant_ref": "MRC-A-1001", "purpose_code": "evidence_quality_review",
                                             "justification": "Review queue item DEMO-7", "hours": 2}).json()
    assert case["state"] == "active"
    dash = an.get(f"/api/v1/analyst/cases/{case['id']}/dashboard")
    assert dash.status_code == 200
    d = dash.json()
    assert {"analytics", "review_flags", "imports", "coverage", "snapshots", "grants", "audit_trail"} <= set(d)
    assert an.get(f"/api/v1/analyst/cases/{case['id']}/transactions?limit=5").status_code == 200

    # Another analyst cannot use this case.
    with SessionLocal() as db:
        db.add(User(email="analyst2@demo.inclusion.test", password_hash=hash_password("demo1234"), role="analyst",
                    display_name="Second analyst (SYNTHETIC)"))
        db.commit()
    an2 = Api(client, "analyst2@demo.inclusion.test")
    assert an2.get(f"/api/v1/analyst/cases/{case['id']}/dashboard").status_code == 404

    # Expired and closed cases expose nothing.
    with SessionLocal() as db:
        db.get(AnalystAccessCase, case["id"]).expires_at = utcnow() - timedelta(minutes=1)
        db.commit()
    r = an.get(f"/api/v1/analyst/cases/{case['id']}/dashboard")
    assert r.status_code == 403 and r.json()["error"]["code"] == "case_expired"
    c2 = an.post("/api/v1/analyst/cases", {"merchant_ref": "MRC-A-1001", "purpose_code": "compliance_audit",
                                           "justification": "Audit sample DEMO-9"}).json()
    an.post(f"/api/v1/analyst/cases/{c2['id']}/close")
    assert an.get(f"/api/v1/analyst/cases/{c2['id']}/dashboard").json()["error"]["code"] == "case_closed"

    # Other roles never reach analyst endpoints.
    for email in (MERCHANT_A, SPONSOR, INSTITUTION_A, "reviewer@demo.inclusion.test"):
        assert Api(client, email).get("/api/v1/analyst/purposes").status_code == 403, email
        assert Api(client, email).get(f"/api/v1/analyst/cases/{case['id']}/dashboard").status_code == 403, email
    assert {"analyst.case_opened", "analyst.dashboard_viewed", "analyst.transactions_viewed",
            "analyst.access_denied", "analyst.case_closed"} <= _actions()


def test_partner_request_consent_scope_revocation_expiry(client):
    a, b = Api(client, MERCHANT_A), Api(client, MERCHANT_B)
    ia, ib, ic = Api(client, INSTITUTION_A), Api(client, INSTITUTION_B), Api(client, INSTITUTION_C)
    body = {"merchant_ref": "MRC-A-1001", "purpose": "Working-capital microloan pre-assessment",
            "scope_items": ["score", "history_summary"], "duration_days": 30}
    req = ia.post("/api/v1/institution/access-requests", body)
    assert req.status_code == 201 and req.json()["status"] == "pending" and not req.json()["report_available"]
    rid = req.json()["id"]
    assert ia.post("/api/v1/institution/access-requests", body).json()["error"]["code"] == "request_pending"
    before = ia.get(f"/api/v1/institution/access-requests/{rid}/report")
    assert before.status_code == 403 and before.json()["error"]["code"] == "request_pending"
    assert "report" not in before.json()

    # Only the named applicant sees and decides.
    assert b.get("/api/v1/consent/requests").json() == []
    assert b.post(f"/api/v1/consent/requests/{rid}/approve", {}).status_code == 404
    mine = a.get("/api/v1/consent/requests").json()
    assert mine[0]["institution"]["name"].startswith("Institution A") and mine[0]["purpose"] == body["purpose"]
    widened = a.post(f"/api/v1/consent/requests/{rid}/approve", {"scope_items": ["score", "evidence_confidence"]})
    assert widened.json()["error"]["code"] == "scope_widened"
    ok = a.post(f"/api/v1/consent/requests/{rid}/approve", {"scope_items": ["score"]})
    assert ok.status_code == 200 and ok.json()["status"] == "approved"

    rep = ia.get(f"/api/v1/institution/access-requests/{rid}/report")
    assert rep.status_code == 200
    report = rep.json()["report"]
    assert "score" in report and "history" not in report and "evidence" not in report
    assert [s["item"] for s in report["authorized_scope"]] == ["score"]
    text = json.dumps(report)
    assert "rule_code" not in text and "open_flags" not in text and "raw" not in report
    assert ib.get(f"/api/v1/institution/access-requests/{rid}/report").status_code == 404  # other partner
    assert ib.get(f"/api/v1/institution/access-requests/{rid}/report.html").status_code == 404
    html = ia.get(f"/api/v1/institution/access-requests/{rid}/report.html")
    assert html.status_code == 200 and "Partner report" in html.text and "Monthly history" not in html.text

    assert a.post(f"/api/v1/consent/requests/{rid}/revoke").json()["status"] == "revoked"
    after = ia.get(f"/api/v1/institution/access-requests/{rid}/report")
    assert after.status_code == 403 and after.json()["error"]["code"] == "request_revoked"
    assert ia.get(f"/api/v1/institution/access-requests/{rid}/report.html").status_code == 403

    # Expiry of an approved grant.
    r2 = ia.post("/api/v1/institution/access-requests", {**body, "scope_items": ["history_summary"]}).json()
    a.post(f"/api/v1/consent/requests/{r2['id']}/approve", {})
    with SessionLocal() as db:
        g = db.scalar(select(ShareGrant).order_by(ShareGrant.id.desc()))
        g.expires_at = utcnow() - timedelta(minutes=1)
        db.commit()
    exp = ia.get(f"/api/v1/institution/access-requests/{r2['id']}/report")
    assert exp.status_code == 403 and exp.json()["error"]["code"] == "request_expired"

    # Declined requests expose nothing.
    r3 = ia.post("/api/v1/institution/access-requests", body).json()
    a.post(f"/api/v1/consent/requests/{r3['id']}/decline", {"note": "Not now"})
    assert ia.get(f"/api/v1/institution/access-requests/{r3['id']}/report").json()["error"]["code"] \
        == "request_declined"

    # Unverified partners can neither request nor receive.
    assert ic.post("/api/v1/institution/access-requests", body).json()["error"]["code"] == "partner_not_verified"
    insts = {i["name"][:13]: i for i in a.get("/api/v1/institutions").json()}
    assert insts["Institution C"]["verified"] is False
    snap = a.post("/api/v1/assessments", {}).json()
    share = a.post(f"/api/v1/assessments/{snap['id']}/shares",
                   {"institution_id": insts["Institution C"]["id"], "purpose": "test"})
    assert share.status_code == 403
    # No browse-all directory: unknown references reveal nothing.
    assert ia.post("/api/v1/institution/access-requests", {**body, "merchant_ref": "MRC-Z-0000"}).status_code == 404
    assert {"access_request.created", "access_request.approved", "access_request.revoked",
            "access_request.expired", "access_request.declined", "institution.passport_viewed",
            "institution.report_exported", "institution.access_denied"} <= _actions()


def test_user_initiated_share_is_scope_filtered_without_raw_payload(client):
    a, ia = Api(client, MERCHANT_A), Api(client, INSTITUTION_A)
    snap = a.post("/api/v1/assessments", {}).json()
    inst = next(i["id"] for i in a.get("/api/v1/institutions").json() if i["name"].startswith("Institution A"))
    g = a.post(f"/api/v1/assessments/{snap['id']}/shares",
               {"institution_id": inst, "purpose": "Leasing pre-check", "scope_items": ["history_summary"]})
    assert g.status_code == 201 and g.json()["scope"] == "history_summary"
    view = ia.get(f"/api/v1/institution/passports/{snap['id']}").json()
    assert "payload" not in view and "score" not in view and "score_status" not in view
    assert "history" in view["report"] and "score" not in view["report"]
    assert view["payload_sha256"] == snap["payload_sha256"]
    listed = ia.get("/api/v1/institution/passports").json()
    assert "score" not in listed[0]["snapshot"]
    bad = a.post(f"/api/v1/assessments/{snap['id']}/shares",
                 {"institution_id": inst, "purpose": "x-test", "scope_items": ["everything"]})
    assert bad.status_code == 422


def test_cross_user_and_cross_role_direct_url_denial(client):
    a, b = Api(client, MERCHANT_A), Api(client, MERCHANT_B)
    snap = a.post("/api/v1/assessments", {}).json()
    assert b.get(f"/api/v1/assessments/{snap['id']}").status_code == 404
    assert b.get(f"/api/v1/assessments/{snap['id']}/report.html").status_code == 404
    for email in (SPONSOR, ANALYST, INSTITUTION_A):
        api = Api(client, email)
        assert api.get(f"/api/v1/assessments/{snap['id']}").status_code == 403, email
        assert api.get("/api/v1/progress/summary").status_code == 403, email
        assert api.get("/api/v1/consent/requests").status_code == 403, email
    assert a.get("/api/v1/institution/access-requests").status_code == 403
    assert a.get("/api/v1/admin/campaigns").status_code == 403
    assert a.post("/api/v1/admin/demo/advance-clock", {"days": 1}).status_code == 403
