"""Turn normalized records into canonical events through the shared Poster.

Accounting rules (README section 8):
* COD parcel: gross sale (noncash, accrual), delivery fee (noncash, netted), refund
  (noncash, netted). Cash arrives only through the payout settlement (flow in, net).
  So 100 gross - 8 fee -> 92 net cash receipt; the 92 is never added to the 100.
* Supplier invoice: obligation + purchase_invoice event (noncash). Each payment is a
  separate settled cash outflow allocated to the obligation. Invoice + payment are
  never counted as two expenses.
"""

from __future__ import annotations

from collections import Counter
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import CanonicalEvent
from app.services.evidence.flags import raise_flag
from app.services.evidence.posting import EventSpec, Poster, SourceInfo


def _d(v: str | None) -> date | None:
    return date.fromisoformat(v) if v else None


def post_parcel(poster: Poster, rec: dict, src: SourceInfo) -> None:
    ns, ref = rec["provider_id"], rec["parcel_id"]
    status = rec["status"]
    order_date = _d(rec["order_date"])
    delivered = _d(rec.get("delivered_date"))
    stl = rec.get("settlement_ref")
    sale_date = delivered if status == "delivered" else order_date
    poster.post(EventSpec(kind="sale", category="cod_sale", flow="noncash", amount_millimes=rec["cod_millimes"],
                          event_date=sale_date, status=status, namespace=ns, ref=ref, settlement_ref=stl,
                          simulated=src.simulated,
                          description=f"COD parcel ({status}); cash arrives via payout settlement"), src)
    if rec.get("fee_millimes"):
        poster.post(EventSpec(kind="fee", category="delivery_fee", flow="noncash",
                              amount_millimes=rec["fee_millimes"], event_date=sale_date, status="documented",
                              namespace=ns, ref=ref, settlement_ref=stl, simulated=src.simulated,
                              description="Delivery fee netted from COD payout"), src)
    if rec.get("refund_millimes"):
        poster.post(EventSpec(kind="refund", category="customer_refund", flow="noncash",
                              amount_millimes=rec["refund_millimes"], event_date=sale_date, status="documented",
                              namespace=ns, ref=ref, settlement_ref=stl, simulated=src.simulated,
                              description="Customer refund netted from COD payout"), src)


def post_settlement(poster: Poster, rec: dict, src: SourceInfo) -> None:
    amount = rec["settlement_millimes"]
    poster.post(EventSpec(kind="payment", category="cod_settlement" if amount >= 0 else "delivery_net_charge",
                          flow="in" if amount >= 0 else "out", amount_millimes=abs(amount),
                          event_date=_d(rec["settlement_date"]), status="settled", namespace=rec["provider_id"],
                          ref=rec["settlement_ref"], settlement_ref=rec["settlement_ref"], simulated=src.simulated,
                          description=f"COD payout batch ({len(rec.get('parcel_ids') or [])} parcels), net of fees"),
                src)


def check_settlements(db: Session, poster: Poster, provider_id: str, settlements: list[dict],
                      batch_id: int | None) -> dict:
    """COD payout must equal delivered COD - fees - refunds of its parcels."""
    checked = mismatched = incomplete = 0
    for s in settlements:
        ref = s["settlement_ref"]
        events = db.scalars(select(CanonicalEvent).where(
            CanonicalEvent.merchant_id == poster.merchant_id, CanonicalEvent.external_namespace == provider_id,
            CanonicalEvent.settlement_ref == ref)).all()
        sale_refs = {e.external_ref for e in events if e.kind == "sale"}
        expected_parcels = set(s.get("parcel_ids") or [])
        if expected_parcels and not expected_parcels <= sale_refs:
            incomplete += 1
            continue
        expected = (sum(e.amount_millimes for e in events if e.kind == "sale" and e.status == "delivered")
                    - sum(e.amount_millimes for e in events if e.kind in ("fee", "refund")))
        stl_event = next((e for e in events if e.kind == "payment" and e.external_ref == ref), None)
        if stl_event is None:
            continue
        checked += 1
        signed = stl_event.amount_millimes if stl_event.flow == "in" else -stl_event.amount_millimes
        if signed != expected:
            mismatched += 1
            stl_event.canonical_state = "quarantined"
            raise_flag(db, merchant_id=poster.merchant_id, rule_code="COD_SETTLEMENT_MISMATCH",
                       explanation=(f"Payout {ref} is {signed} millimes but its parcels imply {expected} "
                                    "(delivered COD - fees - refunds). Payout excluded until reviewed; this can also "
                                    "indicate an incomplete export."),
                       dedup_key=f"CODMISMATCH:{provider_id}:{ref}", event_ids=[stl_event.id], batch_id=batch_id,
                       details={"payout_millimes": signed, "expected_millimes": expected,
                                "parcels": len(sale_refs)})
    return {"settlements_checked": checked, "settlement_mismatches": mismatched,
            "settlements_with_parcels_outside_import": incomplete}


def post_supplier_invoice(poster: Poster, inv: dict, src_invoice: SourceInfo, src_payment: SourceInfo) -> None:
    ns, ref = inv["provider_id"], inv["invoice_id"]
    ob = poster.post_obligation(
        EventSpec(kind="purchase_invoice", category="supplier_invoice", flow="noncash",
                  amount_millimes=inv["total_millimes"], event_date=_d(inv["invoice_date"]), status="documented",
                  namespace=ns, ref=ref, simulated=src_invoice.simulated,
                  description="Supplier invoice: documented payable, not a cash expense"),
        _d(inv.get("due_date")), src_invoice)
    for p in inv.get("payments") or []:
        ev = poster.post(EventSpec(kind="payment", category="supplier_payment", flow="out",
                                   amount_millimes=p["amount_millimes"], event_date=_d(p["paid_date"]),
                                   status="settled", namespace=ns, ref=p["payment_ref"],
                                   simulated=src_payment.simulated, description=f"Payment allocated to {ref}"),
                         src_payment)
        if ob is not None and ev is not None:
            poster.allocate_payment(ob, ev, p["amount_millimes"], _d(p["paid_date"]), src_payment.batch_id)


def ledger_refs(lines: list[dict]) -> list[str]:
    """Content-based references so re-photographing the same ledger page does not
    double count (identical lines in one page get an occurrence index)."""
    seen: Counter = Counter()
    refs = []
    for ln in lines:
        base = f"{ln['date']}:{ln['kind']}:{ln['amount_millimes']}"
        seen[base] += 1
        refs.append(f"{base}:{seen[base]}")
    return refs


def post_ledger_line(poster: Poster, rec: dict, ref: str, src: SourceInfo) -> None:
    sale = rec["kind"] == "sale"
    poster.post(EventSpec(kind="sale" if sale else "payment", category="cash_sale" if sale else "operating_expense",
                          flow="in" if sale else "out", amount_millimes=rec["amount_millimes"],
                          event_date=_d(rec["date"]), status="settled", namespace="merchant-ledger", ref=ref,
                          description=(rec.get("description") or "")[:120]), src)


def flag_import_problems(db: Session, merchant_id: int, batch_id: int, rows) -> list[int]:
    """Batch-level flags for row problems that deserve a review entry."""
    ids = []
    codes = Counter(e["code"] for r in rows for e in (r.errors or []))
    if codes.get("merchant_identity_mismatch"):
        f = raise_flag(db, merchant_id=merchant_id, rule_code="INCONSISTENT_MERCHANT_IDENTITY",
                       explanation=(f"{codes['merchant_identity_mismatch']} row(s) carry a merchant reference that "
                                    "does not match this account's linked partner reference; rows were not posted."),
                       dedup_key=f"MERCHANTID:batch:{batch_id}", batch_id=batch_id)
        ids.append(f.id)
    if codes.get("duplicate_reference"):
        f = raise_flag(db, merchant_id=merchant_id, rule_code="DUPLICATE_EXTERNAL_REFERENCE",
                       explanation=f"{codes['duplicate_reference']} row(s) repeat a reference already in this file; "
                                   "duplicates were not posted.",
                       dedup_key=f"DUPREF:batch:{batch_id}", batch_id=batch_id)
        ids.append(f.id)
    bad_dates = codes.get("future_date", 0) + codes.get("invalid_date", 0)
    if bad_dates:
        f = raise_flag(db, merchant_id=merchant_id, rule_code="INVALID_DATE",
                       explanation=f"{bad_dates} row(s) have invalid or future dates and were not posted.",
                       dedup_key=f"BADDATE:batch:{batch_id}", batch_id=batch_id)
        ids.append(f.id)
    return ids
