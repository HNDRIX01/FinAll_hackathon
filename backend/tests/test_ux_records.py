"""UX simplification backend (D37–D40): automatic source kind, retry after an unconfirmed upload,
invoice payment status and name corrections on review, the plain money history, record detail,
original documents and correction requests. Scores and evidence rules are unchanged."""

from conftest import FIXTURES, MERCHANT_A, MERCHANT_B, Api

STAMPED = "stamped_invoice_imprimerie_ISS-2026-0917.png"
SUPPLIER_CSV = (
    "provider_id,merchant_ref,invoice_id,invoice_date,due_date,total_millimes,paid_millimes,paid_date,payment_ref,status\n"
    "mock-supplier-ges,GES-0042,INV-300,2026-06-01,2026-07-01,300000,200000,2026-06-20,PAY-1,partial\n"
)


def upload_auto(a: Api, name: str, content: bytes | None = None):
    data = content if content is not None else (FIXTURES / "uploads" / name).read_bytes()
    return a.upload_bytes(name, data, "auto")


def rows_of(batch: dict, record_type: str) -> list[dict]:
    return [r for r in batch["rows"] if r["record_type"] == record_type]


def test_auto_source_kind_detects_documents_and_exports(client):
    a = Api(client, MERCHANT_A)
    doc = upload_auto(a, STAMPED).json()
    assert doc["source_kind"] == "document" and doc["status"] == "parsed"
    sup = upload_auto(a, "sup.csv", SUPPLIER_CSV.encode()).json()
    assert sup["source_kind"] == "supplier_export"
    dlv = upload_auto(a, "delivery_export_sdx_overlap_2026-09_2026-11.csv").json()
    assert dlv["source_kind"] == "delivery_export"
    bad = upload_auto(a, "notes.csv", b"name,amount\nbread,2\n")
    assert bad.status_code == 422 and bad.json()["error"]["code"] == "unrecognised_spreadsheet"


def test_retry_after_unconfirmed_upload_is_not_a_duplicate_but_confirmed_file_is(client):
    a = Api(client, MERCHANT_A)
    first = upload_auto(a, STAMPED).json()
    again = upload_auto(a, STAMPED).json()  # e.g. the user cancelled and retried
    assert again["status"] == "parsed" and again["id"] != first["id"]
    assert a.get(f"/api/v1/imports/{first['id']}").json()["status"] == "cancelled"
    assert not any(f["rule_code"] == "DUPLICATE_DOCUMENT" for f in a.get("/api/v1/reviews").json())
    assert a.post(f"/api/v1/imports/{first['id']}/confirm", {"reviewed": True}).status_code == 409
    ok = a.post(f"/api/v1/imports/{again['id']}/confirm", {"reviewed": True})
    assert ok.status_code == 200 and ok.json()["status"] == "confirmed"
    # Confirming twice is idempotent and posts nothing more.
    total = a.get("/api/v1/transactions").json()["total"]
    assert a.post(f"/api/v1/imports/{again['id']}/confirm", {"reviewed": True}).status_code == 200
    assert a.get("/api/v1/transactions").json()["total"] == total
    dup = upload_auto(a, STAMPED).json()
    assert dup["status"] == "duplicate" and dup["duplicate_of_batch_id"] == again["id"]
    assert any(f["rule_code"] == "DUPLICATE_DOCUMENT" for f in a.get("/api/v1/reviews").json())


def test_partly_paid_invoice_keeps_outstanding_balance_and_declared_payment_is_self_reported(client):
    a = Api(client, MERCHANT_A)
    b = upload_auto(a, STAMPED).json()
    total = rows_of(b, "document_invoice")[0]["normalized"]["total_millimes"]
    bad = a.put(f"/api/v1/imports/{b['id']}/payment", {"status": "partial", "paid_date": "2026-09-20",
                                                       "amount_millimes": total})
    assert bad.status_code == 422 and bad.json()["error"]["code"] == "partial_amount"
    r = a.put(f"/api/v1/imports/{b['id']}/payment", {"status": "partial", "paid_date": "2026-09-20",
                                                     "amount_millimes": 300_000})
    assert r.status_code == 200
    pay = rows_of(r.json(), "document_payment")[0]
    assert pay["normalized"]["amount_millimes"] == 300_000 and "amount_millimes" in pay["corrected_fields"]
    a.post(f"/api/v1/imports/{b['id']}/confirm", {"reviewed": True})

    added = a.get(f"/api/v1/history?batch={b['id']}").json()["items"]
    invoice = next(i for i in added if i["type"] == "invoice")
    assert invoice["direction"] == "none" and invoice["status"]["code"] == "partly_paid"
    assert invoice["outstanding_millimes"] == total - 300_000
    payment = next(i for i in added if i["type"] == "money_out")
    assert payment["amount_millimes"] == 300_000
    detail = a.get(f"/api/v1/history/{invoice['event_id']}").json()
    assert detail["payment"]["paid_millimes"] == 300_000 and detail["verification"]["code"] == "recorded"
    ev = a.get(f"/api/v1/transactions/{payment['event_id']}").json()
    assert ev["independently_verified"] is False and ev["evidence"][0]["tier_code"] == "MANUAL_SELF_REPORTED"


def test_unpaid_invoice_posts_no_payment_and_is_never_money_out(client):
    a = Api(client, MERCHANT_A)
    b = upload_auto(a, STAMPED).json()
    assert a.put(f"/api/v1/imports/{b['id']}/payment", {"status": "unpaid"}).status_code == 200
    a.post(f"/api/v1/imports/{b['id']}/confirm", {"reviewed": True})
    added = a.get(f"/api/v1/history?batch={b['id']}").json()["items"]
    assert [i["type"] for i in added] == ["invoice"] and added[0]["status"]["code"] == "unpaid"
    assert a.get("/api/v1/history?view=out").json()["total"] == 0
    assert a.get("/api/v1/history?view=documents").json()["total"] == 1


def test_supplier_name_correction_drops_registry_match_and_date_fix_clears_error(client):
    a = Api(client, MERCHANT_A)
    b = upload_auto(a, STAMPED).json()
    inv = rows_of(b, "document_invoice")[0]
    r = a.patch(f"/api/v1/imports/{b['id']}/rows/{inv['id']}", {"changes": {"issuer_name": "Imprimerie Typo Fix"}})
    assert r.status_code == 200 and "issuer_name" in r.json()["row"]["corrected_fields"]
    a.post(f"/api/v1/imports/{b['id']}/confirm", {"reviewed": True})
    item = next(i for i in a.get(f"/api/v1/history?batch={b['id']}").json()["items"] if i["type"] == "invoice")
    assert item["counterparty"] == "Imprimerie Typo Fix"
    ev = a.get(f"/api/v1/transactions/{item['event_id']}").json()
    assert ev["confidence"] < 90  # the 90 tier needs the registry match on the extracted name



def test_fixing_a_missing_document_date_clears_the_extractor_error(client, db):
    from app.models import ImportRow

    a = Api(client, MERCHANT_A)
    b = upload_auto(a, STAMPED).json()
    inv = rows_of(b, "document_invoice")[0]
    row = db.get(ImportRow, inv["id"])  # simulate an extraction that could not read the date
    row.normalized = {**row.normalized, "invoice_date": None}
    row.errors = [{"field": "document_date", "code": "missing", "message": "document_date is missing"}]
    row.status = "invalid"
    db.commit()
    r = a.patch(f"/api/v1/imports/{b['id']}/rows/{inv['id']}", {"changes": {"invoice_date": "2026-09-17"}})
    assert r.status_code == 200
    assert r.json()["row"]["errors"] == [] and r.json()["row"]["status"] == "valid"
    assert "invoice_date" in r.json()["row"]["corrected_fields"]


def test_history_folds_courier_parcels_and_detail_explains_verification(client):
    a = Api(client, MERCHANT_A)
    b = upload_auto(a, "delivery_export_sdx_overlap_2026-09_2026-11.csv").json()
    a.post(f"/api/v1/imports/{b['id']}/confirm", {"reviewed": True})
    hist = a.get("/api/v1/history?limit=200").json()
    titles = {i["title"] for i in hist["items"]}
    assert "Courier payout" in titles and "Delivery fee" not in titles
    payouts = [i for i in hist["items"] if i["title"] == "Courier payout"]
    assert all(i["direction"] == "in" and i["parcels"] >= 1 for i in payouts)
    detail = a.get(f"/api/v1/history/{payouts[0]['event_id']}").json()
    assert detail["payout"]["parcels"] == payouts[0]["parcels"]
    assert detail["payout"]["net_millimes"] == payouts[0]["amount_millimes"]
    assert detail["verification"]["code"] in ("recorded", "needs_info", "awaiting")
    assert all("confidence" not in k for k in detail["verification"])
    assert detail["sources"][0]["document"]["filename"].endswith(".csv")


def test_correction_request_document_file_and_ownership(client):
    a = Api(client, MERCHANT_A)
    other = Api(client, MERCHANT_B)
    b = upload_auto(a, STAMPED).json()
    a.post(f"/api/v1/imports/{b['id']}/confirm", {"reviewed": True})
    item = a.get(f"/api/v1/history?batch={b['id']}").json()["items"][0]
    detail = a.get(f"/api/v1/history/{item['event_id']}").json()
    doc_id = detail["sources"][0]["document"]["id"]

    f = a.get(f"/api/v1/documents/{doc_id}/file")
    assert f.status_code == 200 and f.headers["content-type"].startswith("image/png")
    assert f.content == (FIXTURES / "uploads" / STAMPED).read_bytes()
    assert other.get(f"/api/v1/documents/{doc_id}/file").status_code == 404
    assert other.get(f"/api/v1/history/{item['event_id']}").status_code == 404
    assert other.post(f"/api/v1/history/{item['event_id']}/correction", {"message": "not mine"}).status_code == 404

    before = a.get("/api/v1/progress/summary").json()
    r = a.post(f"/api/v1/history/{item['event_id']}/correction", {"message": "The amount is wrong"})
    assert r.status_code == 201
    assert a.post(f"/api/v1/history/{item['event_id']}/correction", {"message": "again"}).status_code == 409
    after = a.get(f"/api/v1/history/{item['event_id']}").json()
    assert after["correction_requested"] is True and after["verification"]["code"] == "awaiting"
    assert after["item"]["amount_millimes"] == item["amount_millimes"]
    # The request waits for a reviewer: it does not ask the user to "check records".
    assert a.get("/api/v1/progress/summary").json()["next_step"] == before["next_step"]
    flag = next(x for x in a.get("/api/v1/reviews").json() if x["rule_code"] == "MERCHANT_CORRECTION_REQUEST")
    assert flag["severity"] == "low"
    # The user can withdraw it.
    w = a.post(f"/api/v1/reviews/{flag['id']}/resolve", {"action": "dismiss", "reason": "Found the receipt"})
    assert w.status_code == 200


def test_history_requires_merchant_role(client):
    analyst = Api(client, "analyst@demo.inclusion.test")
    assert analyst.get("/api/v1/history").status_code == 403
    assert analyst.get("/api/v1/documents/1/file").status_code == 403


# ---------------------------------------------------------------- D41: partly paid invoices
# Shape of the live Gemini result for the user's synthetic test invoice (856.800 DT total, 300.000 DT deposit on
# 2026-12-03, 556.800 DT still to pay): the deposit arrived as a `payment` line, with no paid-amount field.
def partial_invoice(**over):
    from app.services.extraction.schema import ExtractionResult

    base = {
        "document_type": "invoice", "issuer_name": "Carthage Accessoires Demo", "document_reference": "TEST-2026-042",
        "document_date": "2026-12-02", "due_date": "2026-12-31", "currency": "TND", "payment_status": "partial",
        "payment_date": "2026-12-03", "payment_reference": "TEST-AC-042", "stated_total_text": "856,800",
        "stated_total_millimes": 856800,
        "lines": [{"kind": "item", "description": "Chemises femme", "amount_text": "360,000"},
                  {"kind": "item", "description": "Sacs a main", "amount_text": "240,000"},
                  {"kind": "item", "description": "Foulards", "amount_text": "120,000"},
                  {"kind": "tax", "description": "TVA (19 %)", "amount_text": "136,800"},
                  {"kind": "payment", "description": "Acompte recu", "amount_text": "300,000"}],
    }
    base.update(over)
    return ExtractionResult.model_validate(base)


def plan(result):
    from datetime import date

    from app.services.ingestion.documents import plan_document

    return plan_document(result, registry=[], doc_sha="a" * 64, today=date(2026, 12, 6), merchant_refs=[])


def payment_of(p):
    return next((r for r in p.rows if r["record_type"] == "document_payment"), None)


def test_partial_invoice_payment_comes_from_the_document_in_every_stated_form():
    # 1. Only a payment line (what Gemini returned): paid amount taken from it, flagged for checking.
    p = plan(partial_invoice())
    pay = payment_of(p)
    assert pay["normalized"]["amount_millimes"] == 300_000 and pay["normalized"]["paid_date"] == "2026-12-03"
    assert pay["normalized"]["payment_ref"] == "TEST-AC-042" and pay["errors"] == []
    assert [w["code"] for w in pay["warnings"]] == ["paid_from_lines"]
    assert p.checks["line_sum"] == "match"  # the payment line is not part of the invoice total
    assert not any("not explicitly stated" in w for w in p.warnings)
    # 2. Stated paid amount and balance that agree: no warning.
    pay = payment_of(plan(partial_invoice(lines=[], amount_paid_text="300,000", balance_due_text="556,800")))
    assert pay["normalized"]["amount_millimes"] == 300_000
    assert [w["code"] for w in pay["warnings"]] == ["convention_applied"]  # only the usual TND-format note
    # 3. Only the remaining balance: paid = total - balance, flagged.
    pay = payment_of(plan(partial_invoice(lines=[], balance_due_text="556,800")))
    assert pay["normalized"]["amount_millimes"] == 300_000 and "paid_from_balance" in [w["code"] for w in pay["warnings"]]
    # 4. Paid + balance does not add up: kept, but flagged for checking.
    pay = payment_of(plan(partial_invoice(lines=[], amount_paid_text="300,000", balance_due_text="500,000")))
    assert "balance_mismatch" in [w["code"] for w in pay["warnings"]]


def test_partial_invoice_without_a_readable_amount_stays_an_obligation():
    p = plan(partial_invoice(lines=[]))
    assert payment_of(p) is None
    assert any("amount paid could not be read" in w for w in p.warnings)
    # A "partial" amount equal to the total is not a partial payment: no payment row is invented.
    assert payment_of(plan(partial_invoice(lines=[], amount_paid_text="856,800"))) is None


def test_partly_paid_upload_shows_the_remaining_balance_after_confirmation(client, monkeypatch):
    from app.api import routes_ingest
    from app.services.extraction.providers import ExtractionOutcome

    class Stub:
        name = "stub"

        def extract(self, content, mime_type):
            return ExtractionOutcome(result=partial_invoice(), provider="stub", is_mock=False, notes=[])

    monkeypatch.setattr(routes_ingest, "get_extractor", lambda: Stub())
    a = Api(client, MERCHANT_A)
    png = (FIXTURES / "uploads" / STAMPED).read_bytes() + b"partial-test"  # a new file hash
    b = a.upload_bytes("Inclusion_Test_Invoice_002.png", png, "auto").json()
    assert b["header"]["payment_status"] == "partial"
    pay = rows_of(b, "document_payment")[0]
    assert pay["normalized"]["amount_millimes"] == 300_000 and pay["corrected_fields"] == []
    assert a.post(f"/api/v1/imports/{b['id']}/confirm", {"reviewed": True}).status_code == 200
    items = a.get(f"/api/v1/history?batch={b['id']}").json()["items"]
    inv = next(i for i in items if i["type"] == "invoice")
    assert inv["status"]["code"] == "partly_paid" and inv["outstanding_millimes"] == 556_800
    out = next(i for i in items if i["type"] == "money_out")
    assert out["amount_millimes"] == 300_000
    ev = a.get(f"/api/v1/transactions/{out['event_id']}").json()
    assert ev["independently_verified"] is False
    assert ev["evidence"][0]["tier_code"] != "MANUAL_SELF_REPORTED"  # stated on the document, not a user correction
