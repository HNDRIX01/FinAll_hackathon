"""Per-row validation and normalization for structured exports (delivery, supplier).

Returns normalized records plus per-row errors/warnings. Invalid rows are never posted.
Column contracts are documented in README section 5."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from app.core.money import AmountParseError, parse_millimes_field

DELIVERY_COLUMNS = ["provider_id", "merchant_ref", "parcel_id", "order_date", "delivered_date", "status",
                    "cod_millimes", "fee_millimes", "settlement_ref", "settlement_date",
                    "settlement_millimes", "refund_millimes"]
DELIVERY_REQUIRED = ["provider_id", "merchant_ref", "parcel_id", "order_date", "status",
                     "cod_millimes", "fee_millimes"]
SUPPLIER_COLUMNS = ["provider_id", "merchant_ref", "invoice_id", "invoice_date", "due_date",
                    "total_millimes", "paid_millimes", "paid_date", "payment_ref", "status"]
SUPPLIER_REQUIRED = ["provider_id", "merchant_ref", "invoice_id", "invoice_date", "total_millimes"]
DELIVERY_STATUSES = {"delivered", "returned", "in_transit"}


@dataclass
class RowContext:
    today: date
    known_providers: set[str]
    account_refs: dict[str, str]  # provider_id -> server-owned merchant_ref
    seen_refs: set[str] = field(default_factory=set)


def missing_columns(header: list[str], required: list[str]) -> list[str]:
    return [c for c in required if c not in header]


def _date(raw: dict, key: str, errors: list, today: date, required: bool = True, future_ok=False) -> date | None:
    v = (raw.get(key) or "").strip()
    if not v:
        if required:
            errors.append({"field": key, "code": "missing", "message": f"{key} is required"})
        return None
    try:
        d = date.fromisoformat(v)
    except ValueError:
        errors.append({"field": key, "code": "invalid_date", "message": f"{key} must be an ISO date (YYYY-MM-DD)"})
        return None
    if not future_ok and d > today:
        errors.append({"field": key, "code": "future_date", "message": f"{key} {d} is in the future"})
    return d


def _money(raw: dict, key: str, errors: list, required: bool = True) -> int | None:
    v = raw.get(key)
    if v is None or str(v).strip() == "":
        if required:
            errors.append({"field": key, "code": "missing", "message": f"{key} is required"})
        return None
    try:
        return parse_millimes_field(v)
    except AmountParseError as exc:
        errors.append({"field": key, "code": exc.code, "message": exc.message})
        return None


def _identity(raw: dict, ctx: RowContext, errors: list, warnings: list) -> str | None:
    provider = (raw.get("provider_id") or "").strip()
    if not provider:
        errors.append({"field": "provider_id", "code": "missing", "message": "provider_id is required"})
        return None
    if provider not in ctx.known_providers:
        errors.append({"field": "provider_id", "code": "unknown_provider",
                       "message": f"Unknown provider {provider!r}; not in partner registry"})
        return provider
    mref = (raw.get("merchant_ref") or "").strip()
    expected = ctx.account_refs.get(provider)
    if expected is None:
        warnings.append({"field": "merchant_ref", "code": "unverified_merchant_ref",
                         "message": "No linked account for this provider: merchant reference cannot be checked"})
    elif mref != expected:
        errors.append({"field": "merchant_ref", "code": "merchant_identity_mismatch",
                       "message": "merchant_ref does not match this merchant's linked account for the provider"})
    return provider


def validate_delivery_row(raw: dict, ctx: RowContext) -> tuple[dict, list, list]:
    errors: list = []
    warnings: list = []
    provider = _identity(raw, ctx, errors, warnings)
    parcel_id = (raw.get("parcel_id") or "").strip()
    if not parcel_id:
        errors.append({"field": "parcel_id", "code": "missing", "message": "parcel_id is required"})
    elif f"{provider}:{parcel_id}" in ctx.seen_refs:
        errors.append({"field": "parcel_id", "code": "duplicate_reference",
                       "message": f"parcel_id {parcel_id} appears more than once in this file"})
    else:
        ctx.seen_refs.add(f"{provider}:{parcel_id}")
    status = (raw.get("status") or "").strip().lower()
    if status not in DELIVERY_STATUSES:
        errors.append({"field": "status", "code": "invalid_status",
                       "message": f"status must be one of {sorted(DELIVERY_STATUSES)}"})
    order_date = _date(raw, "order_date", errors, ctx.today)
    delivered_date = _date(raw, "delivered_date", errors, ctx.today, required=(status == "delivered"))
    if status != "delivered" and delivered_date:
        errors.append({"field": "delivered_date", "code": "inconsistent",
                       "message": "Only delivered parcels may have a delivered_date"})
    if order_date and delivered_date and delivered_date < order_date:
        errors.append({"field": "delivered_date", "code": "inconsistent",
                       "message": "delivered_date precedes order_date"})
    cod = _money(raw, "cod_millimes", errors)
    fee = _money(raw, "fee_millimes", errors)
    refund = _money(raw, "refund_millimes", errors, required=False) or 0
    if cod is not None and refund > cod:
        errors.append({"field": "refund_millimes", "code": "inconsistent", "message": "refund exceeds COD amount"})
    stl_ref = (raw.get("settlement_ref") or "").strip() or None
    stl_date = stl_amount = None
    if stl_ref:
        stl_date = _date(raw, "settlement_date", errors, ctx.today)
        v = (raw.get("settlement_millimes") or "").strip()
        if not v:
            errors.append({"field": "settlement_millimes", "code": "missing",
                           "message": "settlement_millimes required with settlement_ref"})
        else:
            try:
                stl_amount = int(v)
            except ValueError:
                errors.append({"field": "settlement_millimes", "code": "invalid",
                               "message": "settlement_millimes must be an integer"})
    normalized = {
        "provider_id": provider, "merchant_ref": (raw.get("merchant_ref") or "").strip(),
        "parcel_id": parcel_id, "order_date": order_date.isoformat() if order_date else None,
        "delivered_date": delivered_date.isoformat() if delivered_date else None, "status": status,
        "cod_millimes": cod, "fee_millimes": fee, "refund_millimes": refund,
        "settlement_ref": stl_ref, "settlement_date": stl_date.isoformat() if stl_date else None,
        "settlement_millimes": stl_amount,
    }
    return normalized, errors, warnings


def validate_supplier_row(raw: dict, ctx: RowContext) -> tuple[dict, list, list]:
    errors: list = []
    warnings: list = []
    provider = _identity(raw, ctx, errors, warnings)
    invoice_id = (raw.get("invoice_id") or "").strip()
    if not invoice_id:
        errors.append({"field": "invoice_id", "code": "missing", "message": "invoice_id is required"})
    invoice_date = _date(raw, "invoice_date", errors, ctx.today)
    due_date = _date(raw, "due_date", errors, ctx.today, required=False, future_ok=True)
    if not (raw.get("due_date") or "").strip():
        warnings.append({"field": "due_date", "code": "missing_noncritical",
                         "message": "No due date: invoice cannot be used for payment reliability"})
    if invoice_date and due_date and due_date < invoice_date:
        errors.append({"field": "due_date", "code": "inconsistent", "message": "due_date precedes invoice_date"})
    total = _money(raw, "total_millimes", errors)
    if total == 0:
        errors.append({"field": "total_millimes", "code": "invalid", "message": "total must be positive"})
    paid = _money(raw, "paid_millimes", errors, required=False)
    payment = None
    if paid:
        paid_date = _date(raw, "paid_date", errors, ctx.today)
        pref = (raw.get("payment_ref") or "").strip()
        if not pref:
            errors.append({"field": "payment_ref", "code": "missing",
                           "message": "payment_ref required for a payment row"})
        elif f"{provider}:pay:{pref}" in ctx.seen_refs:
            errors.append({"field": "payment_ref", "code": "duplicate_reference",
                           "message": f"payment_ref {pref} appears more than once in this file"})
        else:
            ctx.seen_refs.add(f"{provider}:pay:{pref}")
        if invoice_date and paid_date and paid_date < invoice_date:
            warnings.append({"field": "paid_date", "code": "payment_before_invoice",
                             "message": "Payment dated before invoice date (advance payment?)"})
        payment = {"payment_ref": pref, "paid_date": paid_date.isoformat() if paid_date else None,
                   "amount_millimes": paid}
    normalized = {
        "provider_id": provider, "merchant_ref": (raw.get("merchant_ref") or "").strip(),
        "invoice_id": invoice_id, "invoice_date": invoice_date.isoformat() if invoice_date else None,
        "due_date": due_date.isoformat() if due_date else None, "total_millimes": total,
        "payment": payment, "status": (raw.get("status") or "").strip().lower() or None,
    }
    return normalized, errors, warnings
