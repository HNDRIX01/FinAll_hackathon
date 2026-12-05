"""Authentication, tenant isolation, passports, grants, expiry and revocation."""

from datetime import timedelta

from conftest import FARMER_D, INSTITUTION_A, INSTITUTION_B, MERCHANT_A, MERCHANT_B, MERCHANT_C, Api

from app.core.database import SessionLocal
from app.core.time import utcnow
from app.models import ShareGrant

PERIOD = {"period_from": "2025-12-01", "period_to": "2026-11-30", "as_of": "2026-12-01"}


def test_health_and_auth(client):
    assert client.get("/api/v1/health").json()["status"] == "ok"
    assert client.get("/api/v1/me").status_code == 401
    assert client.get("/api/v1/me", headers={"Authorization": "Bearer junk"}).status_code == 401
    assert client.post("/api/v1/auth/login", json={"email": MERCHANT_A, "password": "wrong"}).status_code == 401
    me = Api(client, MERCHANT_A).get("/api/v1/me").json()
    assert me["role"] == "merchant" and me["merchant"]["public_ref"] == "MRC-A-1001"


def test_role_boundaries(client):
    inst = Api(client, INSTITUTION_A)
    merch = Api(client, MERCHANT_A)
    assert inst.get("/api/v1/transactions").status_code == 403
    assert inst.post("/api/v1/assessments", PERIOD).status_code == 403
    assert merch.get("/api/v1/institution/passports").status_code == 403


def test_empty_merchant_passport_score_unavailable_not_zero(client):
    a = Api(client, MERCHANT_A)
    snap = a.post("/api/v1/assessments", PERIOD).json()
    assert snap["score"] is None and snap["score_status"] == "no_data"
    assert snap["payload"]["analytics"]["score"]["score_display"] == "Not enough evidence"


def test_incomplete_and_seasonal_merchants_get_no_score(client):
    c = Api(client, MERCHANT_C).get("/api/v1/analytics?from=2025-12-01&to=2026-11-30&as_of=2026-12-01").json()
    assert c["score"]["score"] is None and c["score"]["status"] == "insufficient_information"
    assert c["evidence"]["overall"]["verified_coverage_pct"] == 0.0
    d = Api(client, FARMER_D).get("/api/v1/analytics?from=2025-12-01&to=2026-11-30&as_of=2026-12-01").json()
    assert d["score"]["status"] == "seasonal_profile_unsupported" and d["score"]["score"] is None
    assert d["seasonal_pattern"]["revenue_by_year_millimes"]


def test_cross_tenant_reads_denied(client):
    a, b = Api(client, MERCHANT_A), Api(client, MERCHANT_B)
    ev = a.post("/api/v1/ledger/entries", {"entry_date": "2026-11-01", "kind": "sale",
                                           "amount_millimes": 1000}).json()["event"]
    snap = a.post("/api/v1/assessments", PERIOD).json()
    assert b.get(f"/api/v1/transactions/{ev['id']}").status_code == 404
    assert b.get(f"/api/v1/assessments/{snap['id']}").status_code == 404
    assert b.get(f"/api/v1/assessments/{snap['id']}/report.html").status_code == 404
    assert b.post(f"/api/v1/assessments/{snap['id']}/shares",
                  {"institution_id": 1, "purpose": "steal"}).status_code == 404
    assert b.get("/api/v1/transactions").json()["total"] == 0
    tx = a.get(f"/api/v1/transactions/{ev['id']}").json()
    assert b.get(f"/api/v1/evidence/{tx['evidence'][0]['id']}").status_code == 404


def test_snapshot_immutable_and_versioned(client):
    a = Api(client, MERCHANT_A)
    s1 = a.post("/api/v1/assessments", PERIOD).json()
    a.post("/api/v1/ledger/entries", {"entry_date": "2026-11-01", "kind": "sale", "amount_millimes": 5000})
    s2 = a.post("/api/v1/assessments", PERIOD).json()
    assert (s1["version"], s2["version"]) == (1, 2)
    again = a.get(f"/api/v1/assessments/{s1['id']}").json()
    assert again["payload_sha256"] == s1["payload_sha256"] and again["payload"] == s1["payload"]
    assert s2["payload_sha256"] != s1["payload_sha256"]
    p = s2["payload"]
    assert p["policies"]["score"] == "complementary-score-policy-v1-demo"
    assert p["policies"]["evidence_confidence"] == "evidence-confidence-policy-v1"
    assert p["evidence_lineage"]["canonical_events"] == 1
    html = a.get(f"/api/v1/assessments/{s2['id']}/report.html").text
    assert "complementary-score-policy-v1-demo" in html and "SYNTHETIC DEMO" in html


def test_share_grant_isolation_revocation_and_expiry(client):
    a = Api(client, MERCHANT_A)
    ia, ib = Api(client, INSTITUTION_A), Api(client, INSTITUTION_B)
    snap = a.post("/api/v1/assessments", PERIOD).json()
    insts = {i["name"][:13]: i["id"] for i in a.get("/api/v1/institutions").json()}
    assert ia.get(f"/api/v1/institution/passports/{snap['id']}").status_code == 404  # no grant yet
    g = a.post(f"/api/v1/assessments/{snap['id']}/shares",
               {"institution_id": insts["Institution A"], "purpose": "test", "expires_in_days": 10}).json()
    assert g["state"] == "active"
    view = ia.get(f"/api/v1/institution/passports/{snap['id']}")
    assert view.status_code == 200 and view.json()["payload_sha256"] == snap["payload_sha256"]
    assert ib.get(f"/api/v1/institution/passports/{snap['id']}").status_code == 404
    assert ib.get("/api/v1/institution/passports").json() == []
    assert a.delete(f"/api/v1/shares/{g['id']}").json()["state"] == "revoked"
    denied = ia.get(f"/api/v1/institution/passports/{snap['id']}")
    assert denied.status_code == 403 and denied.json()["error"]["code"] == "grant_revoked"
    listed = ia.get("/api/v1/institution/passports").json()
    assert listed[0]["state"] == "revoked" and "snapshot" not in listed[0]
    # Expiry
    g2 = a.post(f"/api/v1/assessments/{snap['id']}/shares",
                {"institution_id": insts["Institution B"], "purpose": "test", "expires_in_days": 1}).json()
    with SessionLocal() as db:
        row = db.get(ShareGrant, g2["id"])
        row.expires_at = utcnow() - timedelta(minutes=1)
        db.commit()
    r = ib.get(f"/api/v1/institution/passports/{snap['id']}")
    assert r.status_code == 403 and r.json()["error"]["code"] == "grant_expired"


def test_access_is_audited(client):
    from sqlalchemy import select

    from app.models import AuditEvent

    a = Api(client, MERCHANT_A)
    ia = Api(client, INSTITUTION_A)
    snap = a.post("/api/v1/assessments", PERIOD).json()
    ia.get(f"/api/v1/institution/passports/{snap['id']}")
    with SessionLocal() as db:
        actions = set(db.scalars(select(AuditEvent.action)).all())
    assert {"passport.snapshot_created", "institution.access_denied", "auth.login"} <= actions
