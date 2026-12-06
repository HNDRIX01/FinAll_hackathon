"""Deterministic validation of an ExtractionResult into reviewable records.

The LLM output is untrusted. Here we parse amounts/dates ourselves, run structure
checks (line sum vs stated total, dates, reference, currency), check the issuer
against the synthetic registry and produce preview rows. Document totals and lines
are different metrics: only one of them is posted (the total), never both."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date

from app.core.money import AmountParseError, normalize_currency, parse_document_amount
from app.services.extraction.schema import ExtractionResult

SUPPORTED_POSTABLE = {"invoice", "receipt", "ledger"}
TOTAL_LINE_KINDS = {"item", "tax", "purchase", "expense", "fee"}


@dataclass
class IssuerInfo:
    registry_match: bool
    identifiable: bool
    namespace: str
    partner_id: str | None
    registry_name: str | None


@dataclass
class DocumentPlan:
    document_type: str
    rows: list[dict]  # each: {record_type, normalized, errors, warnings, raw}
    checks: dict
    warnings: list[str]
    issuer: IssuerInfo | None
    extraction_quality: dict
    merchant_ref_mismatch: bool = False
    attestation: dict | None = None
    line_items: list[dict] = field(default_factory=list)


def _slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:60]


def _alnum(s: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", s.upper())


def _iso(value: str | None, field_name: str, errors: list, today: date, required: bool) -> str | None:
    if not value:
        if required:
            errors.append({"field": field_name, "code": "missing", "message": f"{field_name} is missing"})
        return None
    try:
        d = date.fromisoformat(value)
    except ValueError:
        errors.append({"field": field_name, "code": "invalid_date", "message": f"{field_name} is not a valid date"})
        return None
    if d > today and field_name not in ("due_date",):
        errors.append({"field": field_name, "code": "future_date", "message": f"{field_name} {d} is in the future"})
    return d.isoformat()


def resolve_issuer(result: ExtractionResult, registry: list[dict], doc_sha: str) -> IssuerInfo:
    """registry: [{name, tax_identifier, partner_id}]. Match on business tax identifier."""
    if result.issuer_identifier:
        for r in registry:
            if _alnum(r["tax_identifier"]) == _alnum(result.issuer_identifier):
                ns = r["partner_id"] or f"issuer:{r['tax_identifier']}"
                return IssuerInfo(True, True, ns, r["partner_id"], r["name"])
        return IssuerInfo(False, True, f"issuer:{_alnum(result.issuer_identifier)}", None, None)
    if result.issuer_name:
        return IssuerInfo(False, True, f"issuer-name:{_slug(result.issuer_name)}", None, None)
    return IssuerInfo(False, False, f"document:{doc_sha[:16]}", None, None)


def _partial_payment_row(result: ExtractionResult, total: int | None, reference: str, line_items: list[dict],
                         issuer: IssuerInfo | None, tnd_doc: bool, amount, today: date) -> dict | None:
    """Payment row for an invoice that states a partial payment (D41), or None when the paid amount cannot be
    established. Sources, in order: the stated paid amount, the document's payment lines, total minus the stated
    balance. Everything is parsed deterministically; the model's numbers are only cross-checked."""
    if total is None or total <= 0:
        return None
    errs: list = []
    warns: list = []
    paid = None
    if result.amount_paid_text or result.amount_paid_millimes is not None:
        paid = amount(result.amount_paid_text, result.amount_paid_millimes, "amount_millimes", errs, warns)
    if paid is None:
        lines = [li for li in line_items if li["kind"] == "payment" and not li["errors"] and li["amount_millimes"]]
        if lines:
            paid = sum(li["amount_millimes"] for li in lines)
            warns.append({"field": "amount_millimes", "code": "paid_from_lines",
                          "message": "Amount paid taken from the payment line(s) on the document; confirm during review"})
    balance = None
    if result.balance_due_text:
        try:
            balance, _ = parse_document_amount(result.balance_due_text, tnd_document=tnd_doc)
        except AmountParseError:
            balance = None
    if paid is None and balance is not None and 0 < balance < total:
        paid = total - balance
        warns.append({"field": "amount_millimes", "code": "paid_from_balance",
                      "message": "Amount paid worked out as the total minus the stated balance; confirm during review"})
    if paid is None or not 0 < paid < total:
        return None
    if balance is not None and paid + balance != total:
        warns.append({"field": "amount_millimes", "code": "balance_mismatch",
                      "message": f"Paid {paid} + remaining {balance} millimes does not equal the total {total}"})
    errs = [e for e in errs if e["field"] != "amount_millimes"]
    paid_date = _iso(result.payment_date, "paid_date", errs, today, required=True)
    return {"record_type": "document_payment", "raw": {"source": "extraction_header", "partial": True},
            "errors": errs, "warnings": warns,
            "normalized": {"invoice_reference": reference,
                           "payment_ref": result.payment_reference or f"{reference}-PAYMENT",
                           "paid_date": paid_date, "amount_millimes": paid,
                           "namespace": issuer.namespace if issuer else None,
                           "missing_noncritical": [] if result.payment_reference else ["payment_reference"]}}


def plan_document(result: ExtractionResult, *, registry: list[dict], doc_sha: str, today: date,
                  merchant_refs: list[str]) -> DocumentPlan:
    warnings = list(result.warnings)
    checks: dict = {}
    rows: list[dict] = []
    doc_type = result.document_type
    quality = {
        "provider_warnings": len(result.warnings),
        "unreadable_fields": list(result.unreadable_fields),
        "note": "Extraction quality is separate from source confidence and never upgrades trust",
    }

    try:
        currency = normalize_currency(result.currency)
        checks["currency"] = "TND" if currency else "not_stated"
    except AmountParseError as exc:
        checks["currency"] = "unsupported"
        currency = None
        warnings.append(exc.message)
    tnd_doc = currency == "TND"

    def amount(text: str | None, llm_value: int | None, field_name: str, errs: list, warns: list) -> int | None:
        if text:
            try:
                value, note = parse_document_amount(text, tnd_document=tnd_doc)
            except AmountParseError as exc:
                errs.append({"field": field_name, "code": exc.code, "message": exc.message})
                return None
            if note:
                warns.append({"field": field_name, "code": "convention_applied", "message": note})
            if llm_value is not None and llm_value != value:
                warns.append({"field": field_name, "code": "llm_value_disagrees",
                              "message": f"Model suggested {llm_value} millimes; deterministic parse gives {value}"})
            return value
        if llm_value is not None:
            warns.append({"field": field_name, "code": "no_amount_text",
                          "message": "Only the model's numeric value is available; confirm against the document"})
            return llm_value if llm_value > 0 else None
        errs.append({"field": field_name, "code": "missing", "message": f"{field_name} is missing"})
        return None

    issuer = resolve_issuer(result, registry, doc_sha) if doc_type in ("invoice", "receipt") else None
    mismatch = False
    if result.merchant_reference and merchant_refs:
        mr = _alnum(result.merchant_reference)
        mismatch = not any(mr in _alnum(k) or _alnum(k) in mr for k in merchant_refs if k)
        checks["merchant_reference"] = "mismatch" if mismatch else "consistent"

    if doc_type not in SUPPORTED_POSTABLE:
        if doc_type in ("delivery_statement", "supplier_statement", "attestation") and result.stated_total_millimes:
            att = {"issuer_name": result.issuer_name, "reference": result.document_reference,
                   "document_date": result.document_date, "stated_total_millimes": result.stated_total_millimes}
            warnings.append("Aggregate statement stored as attestation; no transaction lines are generated")
            return DocumentPlan(doc_type, [], checks, warnings, issuer, quality, mismatch, attestation=att)
        warnings.append("No supported financial facts extracted; use manual entry if the document is relevant")
        return DocumentPlan(doc_type, [], checks, warnings, issuer, quality, mismatch)

    # Line items (reference only, used for the sum check; not posted).
    line_items, line_sum, line_errors = [], 0, False
    for i, line in enumerate(result.lines):
        errs: list = []
        warns: list = []
        val = amount(line.amount_text, line.amount_millimes, f"lines[{i}].amount", errs, warns)
        line_items.append({"index": i, "kind": line.kind, "description": line.description,
                           "amount_millimes": val, "line_date": line.line_date, "errors": errs,
                           "warnings": warns, "page_number": line.page_number})
        if errs:
            line_errors = True
        elif doc_type != "ledger" and line.kind in TOTAL_LINE_KINDS:
            line_sum += val or 0

    if doc_type == "ledger":
        for item, line in zip(line_items, result.lines, strict=True):
            errs = list(item["errors"])
            warns = list(item["warnings"])
            d = _iso(line.line_date, "date", errs, today, required=True)
            kind = "sale" if line.kind in ("sale",) else ("expense" if line.kind in ("expense", "purchase", "payment", "fee") else None)
            if kind is None:
                errs.append({"field": "kind", "code": "unclear_classification",
                             "message": f"Line kind {line.kind!r} is not a sale or expense"})
            rows.append({"record_type": "ledger_line", "raw": line.model_dump(), "errors": errs, "warnings": warns,
                         "normalized": {"date": d, "kind": kind, "amount_millimes": item["amount_millimes"],
                                        "description": (line.description or "")[:120]}})
        checks["structure"] = "passed" if all(not r["errors"] for r in rows) else "failed"
        return DocumentPlan(doc_type, rows, checks, warnings, None, quality, mismatch, line_items=line_items)

    # Invoice / receipt: post the stated total once.
    head_errs: list = []
    head_warns: list = []
    total = amount(result.stated_total_text, result.stated_total_millimes, "total_millimes", head_errs, head_warns)
    if total is None and line_items and not line_errors and line_sum > 0:
        head_warns.append({"field": "total_millimes", "code": "total_from_lines",
                           "message": "No stated total: using the sum of lines; confirm during review"})
        head_errs = [e for e in head_errs if e["field"] != "total_millimes"]
        total = line_sum
    doc_date = _iso(result.document_date, "document_date", head_errs, today, required=True)
    due = _iso(result.due_date, "due_date", head_errs, today, required=False) if doc_type == "invoice" else None

    if line_items and not line_errors and total is not None:
        checks["line_sum"] = "match" if line_sum == total else "mismatch"
        if line_sum != total:
            head_warns.append({"field": "total_millimes", "code": "line_sum_mismatch",
                               "message": f"Lines sum to {line_sum} millimes but stated total is {total}"})
    else:
        checks["line_sum"] = "not_checkable"
    checks["reference"] = "present" if result.document_reference else "missing"
    checks["dates"] = "valid" if not any(e["field"] in ("document_date", "due_date") for e in head_errs) else "invalid"
    checks["structure"] = ("passed" if checks["line_sum"] == "match" and checks["reference"] == "present"
                           and checks["dates"] == "valid" and checks["currency"] == "TND" else "failed")
    missing_noncritical = []
    if not result.document_reference:
        missing_noncritical.append("document_reference")
    if checks["currency"] == "not_stated":
        missing_noncritical.append("currency")
    if doc_type == "invoice" and not result.due_date:
        missing_noncritical.append("due_date")

    reference = result.document_reference or f"DOC-{doc_sha[:12]}"
    if doc_type == "invoice":
        rows.append({"record_type": "document_invoice", "raw": {"source": "extraction_header"},
                     "errors": head_errs, "warnings": head_warns,
                     "normalized": {"reference": reference, "invoice_date": doc_date, "due_date": due,
                                    "total_millimes": total, "issuer_name": result.issuer_name,
                                    "namespace": issuer.namespace if issuer else None,
                                    "missing_noncritical": missing_noncritical}})
        if result.payment_status == "paid":
            p_errs: list = []
            paid_date = _iso(result.payment_date, "paid_date", p_errs, today, required=True)
            rows.append({"record_type": "document_payment", "raw": {"source": "extraction_header"},
                         "errors": p_errs, "warnings": [],
                         "normalized": {"invoice_reference": reference,
                                        "payment_ref": result.payment_reference or f"{reference}-PAYMENT",
                                        "paid_date": paid_date, "amount_millimes": total,
                                        "namespace": issuer.namespace if issuer else None,
                                        "missing_noncritical": [] if result.payment_reference else ["payment_reference"]}})
        elif result.payment_status == "partial":
            row = _partial_payment_row(result, total, reference, line_items, issuer, tnd_doc, amount, today)
            if row is not None:
                rows.append(row)
            else:
                warnings.append("Invoice marked partly paid, but the amount paid could not be read: enter it during "
                                "review. Until then it is recorded as an obligation only")
        elif result.payment_status in ("unknown", None):
            warnings.append("Invoice payment not explicitly stated: recorded as an obligation only "
                            "(an invoice is not proof of payment)")
    else:  # receipt: proof of a paid expense
        rows.append({"record_type": "document_expense", "raw": {"source": "extraction_header"},
                     "errors": head_errs, "warnings": head_warns,
                     "normalized": {"reference": reference, "date": doc_date, "amount_millimes": total,
                                    "issuer_name": result.issuer_name,
                                    "description": (result.lines[0].description if result.lines else "Receipt") or "Receipt",
                                    "namespace": issuer.namespace if issuer else None,
                                    "missing_noncritical": missing_noncritical}})
    return DocumentPlan(doc_type, rows, checks, warnings, issuer, quality, mismatch, line_items=line_items)
