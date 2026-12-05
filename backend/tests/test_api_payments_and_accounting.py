"""Native settlement rules and core accounting rules through the HTTP API."""

from conftest import MERCHANT_A, MERCHANT_B, Api

Q = "/api/v1/analytics?from=2025-12-01&to=2026-11-30&as_of=2026-12-01"


def pay(api, key, **kw):
    body = {"idempotency_key": f"test-{key}", "kind": "sale", "amount_millimes": 50_000,
            "counterparty_label": "Synthetic customer", "value_date": "2026-11-10", **kw}
    return api.post("/api/v1/demo/payments", body)


def totals(api):
    return api.get(Q).json()["totals"]


def test_settled_app_event_has_100_confidence_and_counts_once(client):
    a = Api(client, MERCHANT_A)
    r = pay(a, "k1")
    assert r.status_code == 201 and r.json()["status"] == "settled" and r.json()["simulated"] is True
    ev = a.get(f"/api/v1/transactions/{r.json()['event_id']}").json()
    assert ev["confidence"] == 100 and ev["independently_verified"] is True
    assert any("not business purpose" in reason for e in ev["evidence"] for reason in e["reasons"])
    again = pay(a, "k1")
    assert again.status_code == 201 and again.json()["created"] is False and again.json()["id"] == r.json()["id"]
    assert totals(a)["cash_receipts_millimes"] == 50_000


def test_same_idempotency_key_different_payload_conflicts(client):
    a = Api(client, MERCHANT_A)
    pay(a, "k2")
    r = pay(a, "k2", amount_millimes=60_000)
    assert r.status_code == 409


def test_pending_and_failed_excluded_until_settled_and_callback_idempotent(client):
    a = Api(client, MERCHANT_A)
    p = pay(a, "k3", outcome="pending").json()
    f = pay(a, "k4", outcome="failed").json()
    assert p["status"] == "pending" and f["status"] == "failed"
    assert totals(a)["cash_receipts_millimes"] == 0
    pend = a.get(f"/api/v1/transactions/{p['event_id']}").json()
    assert pend["canonical_state"] == "pending_review" and pend["confidence"] is None
    cb = {"callback_id": "cb-1", "status": "settled"}
    assert a.post(f"/api/v1/demo/payments/{p['id']}/callback", cb).status_code == 200
    assert a.post(f"/api/v1/demo/payments/{p['id']}/callback", cb).status_code == 200  # repeat: no-op
    assert totals(a)["cash_receipts_millimes"] == 50_000
    # Settled -> failed is an impossible transition.
    bad = a.post(f"/api/v1/demo/payments/{p['id']}/callback", {"callback_id": "cb-2", "status": "failed"})
    assert bad.status_code == 409


def test_refund_adjusts_once_and_transfer_is_not_sales(client):
    a = Api(client, MERCHANT_A)
    sale = pay(a, "k5", amount_millimes=100_000).json()
    assert pay(a, "k6", kind="refund", amount_millimes=30_000, original_payment_id=sale["id"]).status_code == 201
    assert pay(a, "k7", kind="refund", amount_millimes=80_000, original_payment_id=sale["id"]).status_code == 422
    pay(a, "k8", kind="own_account_transfer", amount_millimes=900_000)
    t = totals(a)
    assert t["gross_revenue_millimes"] == 100_000 and t["refunds_millimes"] == 30_000
    assert t["cash_receipts_millimes"] == 70_000  # transfer excluded, refund deducted once


def test_client_cannot_send_trust_fields(client):
    a = Api(client, MERCHANT_A)
    r = a.post("/api/v1/demo/payments", {"idempotency_key": "k9", "kind": "sale", "amount_millimes": 1000,
                                         "confidence": 100})
    assert r.status_code == 422
    r = a.post("/api/v1/ledger/entries", {"entry_date": "2026-11-01", "kind": "sale", "amount_millimes": 1000,
                                          "independently_verified": True})
    assert r.status_code == 422


def test_split_native_payments_raise_review_signal(client):
    a = Api(client, MERCHANT_A)
    for i in range(3):
        pay(a, f"split-{i}", amount_millimes=9_000, counterparty_label="Same synthetic payer")
    flags = a.get("/api/v1/reviews").json()
    assert any(f["rule_code"] == "SPLIT_NATIVE_TRANSACTIONS" and f["severity"] == "low" for f in flags)


COD_CSV = (
    "provider_id,merchant_ref,parcel_id,order_date,delivered_date,status,cod_millimes,fee_millimes,"
    "settlement_ref,settlement_date,settlement_millimes,refund_millimes\n"
    "mock-delivery-sdx,SDX-M-2002,T-1,2026-05-02,2026-05-04,delivered,100000,8000,STL-T1,2026-05-11,92000,0\n"
)


def test_cod_gross_100_fee_8_net_92_not_double_counted(client):
    b = Api(client, MERCHANT_B)
    batch = b.upload_bytes("cod.csv", COD_CSV.encode(), "delivery_export").json()
    assert batch["summary"]["valid_rows"] == 1
    assert b.post(f"/api/v1/imports/{batch['id']}/confirm", {"reviewed": True}).status_code == 200
    t = totals(b)
    assert t["gross_revenue_millimes"] == 100_000
    assert t["delivery_fees_millimes"] == 8_000
    assert t["cash_receipts_millimes"] == 92_000  # only the net payout is cash
    ev = b.get("/api/v1/transactions?kind=payment").json()["items"][0]
    assert ev["confidence"] == 75 and ev["independently_verified"] is False


def test_cod_payout_mismatch_quarantined(client):
    b = Api(client, MERCHANT_B)
    bad = COD_CSV.replace(",92000,", ",95000,")
    batch = b.upload_bytes("cod_bad.csv", bad.encode(), "delivery_export").json()
    b.post(f"/api/v1/imports/{batch['id']}/confirm", {"reviewed": True})
    assert totals(b)["cash_receipts_millimes"] == 0
    assert any(f["rule_code"] == "COD_SETTLEMENT_MISMATCH" for f in b.get("/api/v1/reviews").json())


SUPPLIER_CSV = (
    "provider_id,merchant_ref,invoice_id,invoice_date,due_date,total_millimes,paid_millimes,paid_date,payment_ref,status\n"
    "mock-supplier-ges,GES-0042,INV-300,2026-06-01,2026-07-01,300000,200000,2026-06-20,PAY-1,partial\n"
)


def test_supplier_invoice_300_paid_200_leaves_100_payable(client):
    a = Api(client, MERCHANT_A)
    batch = a.upload_bytes("sup.csv", SUPPLIER_CSV.encode(), "supplier_export").json()
    a.post(f"/api/v1/imports/{batch['id']}/confirm", {"reviewed": True})
    out = a.get(Q).json()
    assert out["totals"]["operating_outflows_millimes"] == 200_000  # not 500: invoice is not a cash expense
    assert out["totals"]["documented_purchases_millimes"] == 300_000
    assert out["obligations"]["outstanding_accepted_millimes"] == 100_000
    assert out["obligations"]["unpaid_millimes"] == 100_000


def test_duplicate_file_not_counted_twice_and_confidence_unchanged(client):
    a = Api(client, MERCHANT_A)
    first = a.upload_bytes("sup.csv", SUPPLIER_CSV.encode(), "supplier_export").json()
    a.post(f"/api/v1/imports/{first['id']}/confirm", {"reviewed": True})
    before = a.get(Q).json()
    dup = a.upload_bytes("sup_copy.csv", SUPPLIER_CSV.encode(), "supplier_export").json()
    assert dup["status"] == "duplicate" and dup["duplicate_of_batch_id"] == first["id"]
    assert a.post(f"/api/v1/imports/{dup['id']}/confirm", {"reviewed": True}).status_code == 409
    after = a.get(Q).json()
    assert after["totals"] == before["totals"] and after["evidence"] == before["evidence"]
    assert any(f["rule_code"] == "DUPLICATE_DOCUMENT" for f in a.get("/api/v1/reviews").json())


def test_row_validation_identity_mismatch_and_future_dates(client):
    a = Api(client, MERCHANT_A)
    csv = SUPPLIER_CSV + (
        "mock-supplier-ges,GES-9999,INV-301,2026-06-01,2026-07-01,300000,,,,open\n"
        "mock-supplier-ges,GES-0042,INV-302,2031-06-01,2031-07-01,300000,,,,open\n"
        "unknown-provider,GES-0042,INV-303,2026-06-01,2026-07-01,300000,,,,open\n"
        "mock-supplier-ges,GES-0042,INV-304,2026-06-01,2026-07-01,12.5,,,,open\n")
    batch = a.upload_bytes("mixed.csv", csv.encode(), "supplier_export").json()
    codes = [{e["code"] for e in r["errors"]} for r in batch["rows"]]
    assert codes[0] == set()
    assert "merchant_identity_mismatch" in codes[1]
    assert "future_date" in codes[2]
    assert "unknown_provider" in codes[3]
    assert "invalid" in codes[4]
    a.post(f"/api/v1/imports/{batch['id']}/confirm", {"reviewed": True})
    rules = {f["rule_code"] for f in a.get("/api/v1/reviews").json()}
    assert {"INCONSISTENT_MERCHANT_IDENTITY", "INVALID_DATE"} <= rules
    assert a.get(Q).json()["totals"]["documented_purchases_millimes"] == 300_000  # only the valid row


def test_missing_columns_and_unsupported_files(client):
    a = Api(client, MERCHANT_A)
    r = a.upload_bytes("x.csv", b"foo,bar\n1,2\n", "supplier_export")
    assert r.status_code == 201 and r.json()["status"] == "failed"
    assert a.upload_bytes("x.exe", b"MZ\x90\x00binary", "document").status_code == 422
    assert a.upload_bytes("x.csv", b"provider_id\n", "nonsense_kind").status_code == 422
    assert a.upload_bytes("x.csv", SUPPLIER_CSV.encode(), "document").status_code == 422


def test_correction_downgrades_confidence_and_is_audited(client):
    a = Api(client, MERCHANT_A)
    batch = a.upload_bytes("sup.csv", SUPPLIER_CSV.encode(), "supplier_export").json()
    row = batch["rows"][0]
    r = a.patch(f"/api/v1/imports/{batch['id']}/rows/{row['id']}", {"changes": {"total_millimes": 310000}})
    assert r.status_code == 200 and r.json()["row"]["corrected_fields"] == ["total_millimes"]
    assert a.patch(f"/api/v1/imports/{batch['id']}/rows/{row['id']}",
                   {"changes": {"confidence": 100}}).status_code == 422
    a.post(f"/api/v1/imports/{batch['id']}/confirm", {"reviewed": True})
    inv = a.get("/api/v1/transactions?kind=purchase_invoice").json()["items"][0]
    assert inv["amount_millimes"] == 310000 and inv["confidence"] == 30
    assert a.post(f"/api/v1/imports/{batch['id']}/confirm", {"reviewed": True}).status_code == 200  # idempotent


def test_manual_entry_is_30_and_unverified(client):
    a = Api(client, MERCHANT_A)
    r = a.post("/api/v1/ledger/entries", {"entry_date": "2026-11-01", "kind": "sale", "amount_millimes": 45000,
                                          "description": "market"})
    assert r.status_code == 201
    assert r.json()["event"]["confidence"] == 30 and r.json()["event"]["independently_verified"] is False
