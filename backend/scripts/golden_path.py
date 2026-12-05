"""Golden path (README section 13) executed through the real HTTP API in-process.

Usage (after `alembic upgrade head` and `python scripts/seed_demo.py`):
    python scripts/golden_path.py
Everything is SYNTHETIC. Extraction uses the configured provider (mock by default)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

FIX = Path(__file__).resolve().parents[1] / "fixtures" / "uploads"
PERIOD = {"period_from": "2025-12-01", "period_to": "2026-11-30", "as_of": "2026-12-01"}
ANALYTICS_Q = "/api/v1/analytics?from=2025-12-01&to=2026-11-30&as_of=2026-12-01"


class Api:
    def __init__(self, client: TestClient, email: str, password: str = "demo1234"):
        r = client.post("/api/v1/auth/login", json={"email": email, "password": password})
        r.raise_for_status()
        self.c = client
        self.h = {"Authorization": f"Bearer {r.json()['access_token']}"}

    def get(self, path, expect=200):
        r = self.c.get(path, headers=self.h)
        assert r.status_code == expect, (path, r.status_code, r.text[:500])
        return r.json() if "json" in r.headers.get("content-type", "") else r.text

    def post(self, path, body=None, expect=(200, 201), files=None, data=None):
        r = self.c.post(path, json=body, headers=self.h, files=files, data=data)
        expect = (expect,) if isinstance(expect, int) else expect
        assert r.status_code in expect, (path, r.status_code, r.text[:500])
        return r.json()

    def put(self, path, body):
        r = self.c.put(path, json=body, headers=self.h)
        assert r.status_code == 200, (path, r.status_code, r.text[:500])
        return r.json()

    def delete(self, path, expect=200):
        r = self.c.delete(path, headers=self.h)
        assert r.status_code == expect, (path, r.status_code, r.text[:500])
        return r.json()

    def upload(self, name: str, source_kind: str):
        with (FIX / name).open("rb") as f:
            return self.post("/api/v1/imports/files", files={"file": (name, f.read())},
                             data={"source_kind": source_kind})


def run_golden_path(verbose: bool = False, client: TestClient | None = None) -> dict:
    client = client or TestClient(app)
    log: dict = {}

    def say(step, value):
        log[step] = value
        if verbose:
            print(f"[{step}] {json.dumps(value, default=str)[:400]}")

    m = Api(client, "merchant.a@demo.inclusion.test")
    a0 = m.get(ANALYTICS_Q)
    say("1_empty_passport", {"status": a0["score"]["status"], "score": a0["score"]["score"]})

    # 2. Simulated delivery partner via Python adapter: consent -> preview -> confirm.
    c1 = m.post("/api/v1/consents", {"partner_id": "mock-delivery-sdx", "scope": "delivery_history",
                                     "purpose": "Reconstruct COD sales history for financial passport",
                                     "date_from": "2024-12-01", "date_to": "2026-11-30"})
    b1 = m.post("/api/v1/imports/partners", {"partner_id": "mock-delivery-sdx", "consent_id": c1["id"],
                                             "date_from": "2024-12-01", "date_to": "2026-11-30"})
    say("2_delivery_preview", {"rows": b1["summary"]["rows"], "invalid": b1["summary"]["invalid_rows"],
                               "label": b1["header"]["label"]})
    b1c = m.post(f"/api/v1/imports/{b1['id']}/confirm", {"reviewed": True})
    say("2_delivery_confirmed", b1c["summary"]["posting"] | {k: v for k, v in b1c["summary"].items()
                                                             if k.startswith("settlement")})

    # 3. Supplier connector + supplier CSV export + stamped invoice + handwritten ledger + manual entry.
    c2 = m.post("/api/v1/consents", {"partner_id": "mock-supplier-fst", "scope": "supplier_invoices",
                                     "purpose": "Supplier invoices and payments for reliability indicator",
                                     "date_from": "2024-12-01", "date_to": "2026-11-30"})
    b2 = m.post("/api/v1/imports/partners", {"partner_id": "mock-supplier-fst", "consent_id": c2["id"],
                                             "date_from": "2024-12-01", "date_to": "2026-11-30"})
    m.post(f"/api/v1/imports/{b2['id']}/confirm", {"reviewed": True})
    b3 = m.upload("supplier_export_ges_2024-12_2026-11.csv", "supplier_export")
    b3c = m.post(f"/api/v1/imports/{b3['id']}/confirm", {"reviewed": True})
    say("3_supplier_csv", b3c["summary"]["posting"])
    b4 = m.upload("stamped_invoice_imprimerie_ISS-2026-0917.png", "document")
    say("3_stamped_invoice_preview", {"provider": b4["extraction_provider"], "checks": b4["header"]["checks"],
                                      "issuer": b4["header"]["issuer"]})
    m.post(f"/api/v1/imports/{b4['id']}/confirm", {"reviewed": True})
    tx = m.get("/api/v1/transactions?source_kind=document&limit=5")
    say("3_stamped_invoice_confidence", [(t["kind"], t["confidence"], t["best_tier"]) for t in tx["items"]])
    b5 = m.upload("handwritten_ledger_2026-10.png", "document")
    m.post(f"/api/v1/imports/{b5['id']}/confirm", {"reviewed": True})
    manual = m.post("/api/v1/ledger/entries", {"entry_date": "2026-11-15", "kind": "sale", "amount_millimes": 64000,
                                               "description": "Cash sale at weekly market",
                                               "idempotency_key": "golden-manual-1"})
    say("3_ledger_and_manual", {"manual_confidence": manual["event"]["confidence"]})

    # 4. Simulated native app payments.
    p1 = m.post("/api/v1/demo/payments", {"idempotency_key": "golden-pay-1", "kind": "sale", "amount_millimes": 85000,
                                          "counterparty_label": "Synthetic customer 17", "value_date": "2026-11-21"})
    p1b = m.post("/api/v1/demo/payments", {"idempotency_key": "golden-pay-1", "kind": "sale", "amount_millimes": 85000,
                                           "counterparty_label": "Synthetic customer 17", "value_date": "2026-11-21"})
    p2 = m.post("/api/v1/demo/payments", {"idempotency_key": "golden-pay-2", "kind": "sale", "amount_millimes": 120000,
                                          "counterparty_label": "Synthetic customer 18", "outcome": "pending",
                                          "value_date": "2026-11-27"})
    m.post("/api/v1/demo/payments", {"idempotency_key": "golden-pay-3", "kind": "own_account_transfer",
                                     "amount_millimes": 300000, "counterparty_label": "Own savings account (synthetic)",
                                     "value_date": "2026-11-22"})
    ev1 = m.get(f"/api/v1/transactions/{p1['event_id']}")
    say("4_native_payments", {"settled_confidence": ev1["confidence"], "repeat_created": p1b["created"],
                              "pending_status": p2["status"]})

    # 5. Overlapping export, mismatched invoice copy, repeated upload.
    b6 = m.upload("delivery_export_sdx_overlap_2026-09_2026-11.csv", "delivery_export")
    b6c = m.post(f"/api/v1/imports/{b6['id']}/confirm", {"reviewed": True})
    say("5_overlap_export", b6c["summary"]["posting"])
    mismatch_file = next(p.name for p in FIX.glob("invoice_copy_mismatch_*.pdf"))
    b7 = m.upload(mismatch_file, "document")
    b7c = m.post(f"/api/v1/imports/{b7['id']}/confirm", {"reviewed": True})
    say("5_mismatch_invoice", b7c["summary"]["posting"])
    b8 = m.upload("stamped_invoice_imprimerie_ISS-2026-0917.png", "document")
    say("5_repeat_upload", {"status": b8["status"]})

    # Completeness review and known obligations (merchant declaration).
    cov = {"from": "2024-12-01", "to": "2026-11-30"}
    m.put("/api/v1/profile/coverage", {
        "sales": {"date_from": cov["from"], "date_to": cov["to"], "complete": True},
        "expenses": {"date_from": cov["from"], "date_to": cov["to"], "complete": True},
        "obligations": {"date_from": cov["from"], "date_to": cov["to"], "complete": True},
        "expenses_complete_reviewed": True, "obligations_complete_reviewed": True,
        "recurring_obligations": [
            {"label": "Storage room rent (paid cash, not in records)", "category": "rent",
             "monthly_amount_millimes": 350000, "start_date": "2024-12-01"},
            {"label": "Existing microloan installment (synthetic)", "category": "loan_installment",
             "monthly_amount_millimes": 120000, "start_date": "2025-06-01", "end_date": "2027-05-31"}],
        "note": "SDX courier, app payments and weekly market are the only sales channels (synthetic declaration)"})
    a1 = m.get(ANALYTICS_Q)
    say("6_before_review", {"status": a1["score"]["status"], "score": a1["score"]["score"],
                            "reasons": a1["score"]["reasons"]})

    # Authorized review resolves the conflict.
    rv = Api(client, "reviewer@demo.inclusion.test")
    flags = m.get("/api/v1/reviews?status=open")
    conflict = next(f for f in flags if f["rule_code"] == "CONFLICTING_AMOUNTS")
    rv.post(f"/api/v1/reviews/{conflict['id']}/resolve",
            {"action": "keep_existing", "reason": "Supplier connector record matches payment allocations; "
                                                  "uploaded copy shows a different total (synthetic demo)"})
    a2 = m.get(ANALYTICS_Q)
    say("6_analytics", {"status": a2["score"]["status"], "score": a2["score"]["score"],
                        "subscores": {k: v["value"] for k, v in a2["score"]["subscores"].items()},
                        "evidence_overall": a2["evidence"]["overall"], "reasons": a2["score"]["reasons"]})

    # 7. Passport, grant, institution views, revoke.
    snap = m.post("/api/v1/assessments", PERIOD)
    insts = m.get("/api/v1/institutions")
    inst_a = next(i for i in insts if i["name"].startswith("Institution A"))
    grant = m.post(f"/api/v1/assessments/{snap['id']}/shares",
                   {"institution_id": inst_a["id"], "purpose": "Working-capital financing pre-assessment (synthetic)",
                    "expires_in_days": 30})
    ia = Api(client, "institution.a@demo.inclusion.test")
    ib = Api(client, "institution.b@demo.inclusion.test")
    listed = ia.get("/api/v1/institution/passports")
    viewed = ia.get(f"/api/v1/institution/passports/{snap['id']}")
    ib.get(f"/api/v1/institution/passports/{snap['id']}", expect=404)
    m.delete(f"/api/v1/shares/{grant['id']}")
    ia.get(f"/api/v1/institution/passports/{snap['id']}", expect=403)
    say("7_passport_sharing", {"snapshot_version": snap["version"], "score": snap["score"],
                               "status": snap["score_status"], "institution_a_listed": len(listed),
                               "same_hash": viewed["payload_sha256"] == snap["payload_sha256"],
                               "institution_b": "404 not shared", "after_revoke": "403 revoked"})
    return log


if __name__ == "__main__":
    run_golden_path(verbose=True)
