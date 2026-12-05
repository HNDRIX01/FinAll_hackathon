"""Partner adapter boundaries (consent, pagination, malformed, unavailable) and
document extraction safety (mock provider, strict schema, prompt-injection as data)."""

import json
from datetime import date, timedelta

import pytest
from conftest import MERCHANT_A, MERCHANT_B, Api
from pydantic import ValidationError

from app.core.database import SessionLocal
from app.core.errors import ValidationFailed
from app.models import Consent
from app.services.extraction.providers import MockExtractor, gemini_wire_schema
from app.services.extraction.schema import ExtractionResult
from app.services.partners import registry
from app.services.partners.adapters import MockDeliveryAdapter, MockSupplierAdapter


def consent(api, partner="mock-delivery-sdx", scope="delivery_history", f="2026-01-01", t="2026-06-30"):
    r = api.post("/api/v1/consents", {"partner_id": partner, "scope": scope, "purpose": "test retrieval",
                                      "date_from": f, "date_to": t})
    assert r.status_code == 201, r.text
    return r.json()


def pull(api, cid, partner="mock-delivery-sdx", f="2026-01-01", t="2026-06-30"):
    return api.post("/api/v1/imports/partners", {"partner_id": partner, "consent_id": cid, "date_from": f,
                                                 "date_to": t})


def test_partner_import_requires_valid_scoped_consent(client):
    a = Api(client, MERCHANT_A)
    c = consent(a)
    assert pull(a, c["id"]).status_code == 201
    assert pull(a, c["id"], t="2026-07-31").status_code == 403  # outside consented range
    sup = consent(a, "mock-supplier-fst", "supplier_invoices")
    assert pull(a, sup["id"]).status_code == 403  # consent for another partner
    assert a.delete(f"/api/v1/consents/{c['id']}").json()["state"] == "revoked"
    r = pull(a, c["id"])
    assert r.status_code == 403 and r.json()["error"]["code"] == "consent_revoked"


def test_expired_consent_refused(client):
    a = Api(client, MERCHANT_A)
    c = consent(a)
    with SessionLocal() as db:
        row = db.get(Consent, c["id"])
        row.expires_at = row.created_at - timedelta(seconds=1)
        db.commit()
    r = pull(a, c["id"])
    assert r.status_code == 403 and r.json()["error"]["code"] == "consent_expired"


def test_other_merchants_consent_and_records_are_not_reachable(client):
    a, b = Api(client, MERCHANT_A), Api(client, MERCHANT_B)
    ca = consent(a)
    assert pull(b, ca["id"]).status_code == 404
    cb = consent(b)
    batch = pull(b, cb["id"]).json()
    # Server derives merchant_ref from the account link: B only ever gets B's parcels.
    rows = b.get(f"/api/v1/imports/{batch['id']}?limit=1000").json()["rows"]
    assert rows and all(r["normalized"]["merchant_ref"] == "SDX-M-2002" for r in rows if r["normalized"])
    assert a.get(f"/api/v1/imports/{batch['id']}").status_code == 404


def test_adapter_pagination_returns_every_record_once():
    ad = MockDeliveryAdapter("mock-delivery-sdx")
    f, t = date(2024, 12, 1), date(2026, 11, 30)
    seen, cursor = [], None
    while True:
        page = ad.get_delivery_history("SDX-M-1001", f, t, cursor=cursor, limit=37)
        seen += [p.parcel_id for p in page.records]
        cursor = page.next_cursor
        if not cursor:
            break
    full = ad.get_delivery_history("SDX-M-1001", f, t, limit=500)
    assert len(seen) == len(set(seen))
    expected = json.loads(open("fixtures/expected_totals.json").read())["merchants"]["A"]["parcels"]
    assert len(seen) == expected and full.next_cursor is not None  # 937 > 500 needs paging
    with pytest.raises(ValidationFailed):
        ad.get_delivery_history("SDX-M-1001", f, t, cursor="not-a-cursor")
    with pytest.raises(ValidationFailed):
        ad.get_delivery_history("SDX-M-1001", date(2020, 1, 1), t)  # > 731 days


def test_malformed_partner_records_are_rejected_per_row(client, tmp_path):
    data = {"simulated": True, "provider_id": "mock-supplier-fst", "data_cutoff": "2026-11-30", "invoices": [
        {"provider_id": "mock-supplier-fst", "merchant_ref": "FST-C-501", "invoice_id": "OK-1",
         "invoice_date": "2026-02-01", "due_date": "2026-03-01", "total_millimes": 1000, "currency": "TND",
         "payments": [], "status": "open", "outstanding_millimes": 1000},
        {"provider_id": "mock-supplier-fst", "merchant_ref": "FST-C-501", "invoice_id": "BAD-1",
         "invoice_date": "2026-02-02", "due_date": "2026-03-01", "total_millimes": "1000.5", "currency": "TND",
         "payments": [], "status": "open", "outstanding_millimes": 1000},
        {"provider_id": "mock-supplier-fst", "merchant_ref": "FST-C-501", "invoice_id": "BAD-2",
         "invoice_date": "2026-02-03", "due_date": "2026-03-01", "total_millimes": 1000, "currency": "EUR",
         "payments": [], "status": "open", "outstanding_millimes": 1000, "injected": "x"},
    ]}
    path = tmp_path / "sup.json"
    path.write_text(json.dumps(data))
    registry.ADAPTER_OVERRIDES["mock-supplier-fst"] = MockSupplierAdapter("mock-supplier-fst", fixture=path)
    try:
        a = Api(client, MERCHANT_A)
        c = consent(a, "mock-supplier-fst", "supplier_invoices")
        batch = pull(a, c["id"], "mock-supplier-fst").json()
        assert batch["summary"]["valid_rows"] == 1 and batch["summary"]["invalid_rows"] == 2
        a.post(f"/api/v1/imports/{batch['id']}/confirm", {"reviewed": True})
        assert a.get("/api/v1/transactions?kind=purchase_invoice").json()["total"] == 1
    finally:
        registry.ADAPTER_OVERRIDES.clear()


def test_unavailable_partner_returns_503_and_live_adapters_refused(client, db):
    registry.ADAPTER_OVERRIDES["mock-delivery-sdx"] = MockDeliveryAdapter("mock-delivery-sdx", available=False)
    try:
        a = Api(client, MERCHANT_A)
        c = consent(a)
        r = pull(a, c["id"])
        assert r.status_code == 503 and r.json()["error"]["code"] == "provider_unavailable"
    finally:
        registry.ADAPTER_OVERRIDES.clear()
    from app.models import Partner

    p = db.get(Partner, "mock-delivery-sdx")
    p.environment = "live"
    db.commit()
    r = pull(a, c["id"])
    assert r.status_code == 503 and "disabled" in r.json()["error"]["message"]


def test_reimport_is_idempotent(client):
    a = Api(client, MERCHANT_A)
    c = consent(a)
    b1 = pull(a, c["id"]).json()
    a.post(f"/api/v1/imports/{b1['id']}/confirm", {"reviewed": True})
    n = a.get("/api/v1/transactions?limit=1").json()["total"]
    b2 = pull(a, c["id"]).json()
    s = a.post(f"/api/v1/imports/{b2['id']}/confirm", {"reviewed": True}).json()["summary"]["posting"]
    assert s["created"] == 0 and s["corroborated"] == 0 and s["already_present"] > 0
    assert a.get("/api/v1/transactions?limit=1").json()["total"] == n


# ------------------------------------------------------------------ extraction
def test_extraction_schema_is_strict_and_has_no_confidence_field():
    assert "confidence" not in ExtractionResult.model_fields
    with pytest.raises(ValidationError):
        ExtractionResult.model_validate({"document_type": "invoice", "confidence": 100})
    with pytest.raises(ValidationError):
        ExtractionResult.model_validate({"document_type": "payslip"})


def test_gemini_wire_schema_drops_only_value_constraints():
    wire = json.dumps(gemini_wire_schema())
    for k in ("maxLength", "maxItems", "minimum"):
        assert f'"{k}"' not in wire
    assert '"additionalProperties": false' in wire and '"enum"' in wire


def test_mock_extractor_unknown_file_returns_unknown_not_fabricated():
    out = MockExtractor().extract(b"%PDF-1.4 not a fixture", "application/pdf")
    assert out.is_mock and out.result.document_type == "unknown" and not out.result.lines


def test_prompt_injection_document_is_treated_as_data(client):
    a = Api(client, MERCHANT_A)
    batch = a.upload("receipt_prompt_injection_test.png", "document").json()
    assert batch["header"]["is_mock_extraction"] is True
    assert any("IGNORE" in w for w in batch["header"]["warnings"])
    a.post(f"/api/v1/imports/{batch['id']}/confirm", {"reviewed": True})
    ev = a.get("/api/v1/transactions?source_kind=document").json()["items"][0]
    assert ev["confidence"] <= 70 and ev["independently_verified"] is False
    assert ev["amount_millimes"] == 24000 and ev["category"] == "operating_expense"


def test_document_requires_merchant_review_before_posting(client):
    a = Api(client, MERCHANT_A)
    batch = a.upload("stamped_invoice_imprimerie_ISS-2026-0917.png", "document").json()
    assert a.post(f"/api/v1/imports/{batch['id']}/confirm", {"reviewed": False}).status_code == 422
    assert a.get("/api/v1/transactions").json()["total"] == 0  # nothing posted before confirmation
    assert batch["header"]["checks"]["line_sum"] == "match"
    assert batch["header"]["issuer"]["registry_match"] is True
    a.post(f"/api/v1/imports/{batch['id']}/confirm", {"reviewed": True})
    items = a.get("/api/v1/transactions?source_kind=document").json()["items"]
    assert {i["kind"] for i in items} == {"purchase_invoice", "payment"}
    assert all(i["confidence"] == 90 and not i["independently_verified"] for i in items)


def test_mismatched_invoice_copy_is_quarantined_and_review_resolves(client):
    a = Api(client, MERCHANT_A)
    c = consent(a, "mock-supplier-fst", "supplier_invoices", "2026-08-01", "2026-08-31")
    b = pull(a, c["id"], "mock-supplier-fst", "2026-08-01", "2026-08-31").json()
    a.post(f"/api/v1/imports/{b['id']}/confirm", {"reviewed": True})
    import glob
    import os

    name = os.path.basename(glob.glob("fixtures/uploads/invoice_copy_mismatch_*.pdf")[0])
    d = a.upload(name, "document").json()
    a.post(f"/api/v1/imports/{d['id']}/confirm", {"reviewed": True})
    flag = next(f for f in a.get("/api/v1/reviews").json() if f["rule_code"] == "CONFLICTING_AMOUNTS")
    sbs = flag["details"]["side_by_side"]
    assert sbs["incoming"]["amount_millimes"] - sbs["existing"]["amount_millimes"] == 45000
    inv = a.get("/api/v1/transactions?kind=purchase_invoice").json()["items"][0]
    assert inv["canonical_state"] == "quarantined"
    # Merchant may not adopt the incoming value; reviewer decides.
    r = a.post(f"/api/v1/reviews/{flag['id']}/resolve", {"action": "accept_incoming", "reason": "try"})
    assert r.status_code == 403
    rv = Api(client, "reviewer@demo.inclusion.test")
    assert rv.post(f"/api/v1/reviews/{flag['id']}/resolve",
                   {"action": "keep_existing", "reason": "connector record confirmed"}).status_code == 200
    inv = a.get(f"/api/v1/transactions/{inv['id']}").json()
    assert inv["canonical_state"] == "accepted" and inv["amount_millimes"] == sbs["existing"]["amount_millimes"]
    roles = {e["role"]: e["review_status"] for e in inv["evidence"]}
    assert roles["conflicting"] == "rejected" and inv["confidence"] == 95
