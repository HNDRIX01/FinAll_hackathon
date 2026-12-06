"""Import workflow: upload/retrieve -> parse preview -> review/correct -> confirm.

Nothing is posted to the canonical history before confirmation. Confirmation is
idempotent. Every import (file, partner connector) goes through the same posting,
reconciliation, evidence-confidence and review logic."""

from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.audit import audit
from app.core.errors import Conflict, Forbidden, NotFound, ValidationFailed
from app.core.money import AmountParseError, parse_millimes_field
from app.core.time import today, utcnow
from app.models import (
    AggregateAttestation,
    Consent,
    CoveragePeriod,
    Document,
    ImportBatch,
    ImportRow,
    KnownIssuer,
    Merchant,
    Partner,
    PartnerAccountLink,
)
from app.services.evidence.flags import raise_flag
from app.services.evidence.policy import EvidenceFacts, assess_evidence
from app.services.evidence.posting import EventSpec, Poster, SourceInfo
from app.services.evidence.rules import run_portfolio_rules
from app.services.extraction.providers import DocumentExtractor
from app.services.ingestion import records as rec
from app.services.ingestion.documents import plan_document
from app.services.ingestion.storage import (
    check_size,
    count_pdf_pages,
    safe_filename,
    sha256_hex,
    sniff,
    store,
)
from app.services.ingestion.tabular import read_csv, read_xlsx
from app.services.ingestion.validators import (
    DELIVERY_REQUIRED,
    SUPPLIER_REQUIRED,
    RowContext,
    missing_columns,
    validate_delivery_row,
    validate_supplier_row,
)
from app.services.partners.registry import get_adapter

FILE_SOURCE_KINDS = {"delivery_export", "supplier_export", "document"}
AUTO_SOURCE_KIND = "auto"  # the everyday upload page never asks the user for a technical source kind
EDITABLE_FIELDS = {
    "delivery_parcel": {"status", "delivered_date", "cod_millimes", "fee_millimes", "refund_millimes"},
    "supplier_row": {"invoice_date", "due_date", "total_millimes"},
    "document_invoice": {"reference", "invoice_date", "due_date", "total_millimes", "issuer_name"},
    "document_payment": {"payment_ref", "paid_date", "amount_millimes"},
    "document_expense": {"reference", "date", "amount_millimes", "issuer_name", "description"},
    "ledger_line": {"date", "kind", "amount_millimes", "description"},
}
VALUE_FIELDS = {"cod_millimes", "fee_millimes", "refund_millimes", "total_millimes", "amount_millimes",
                "delivered_date", "invoice_date", "due_date", "paid_date", "date", "status", "kind"}
# A corrected issuer name is tracked like a value correction, but it downgrades only the issuer-registry
# match (the registry was matched against the extracted name, not the typed one).
NAME_FIELDS = {"issuer_name"}
# Extractor errors and warnings are keyed by the document field; corrections use the row field.
FIELD_ALIASES = {"invoice_date": {"document_date"}, "date": {"document_date"},
                 "amount_millimes": {"total_millimes"}, "total_millimes": {"total_millimes"}}


# ------------------------------------------------------------------ context helpers
def account_refs(db: Session, merchant_id: int) -> dict[str, str]:
    links = db.scalars(select(PartnerAccountLink).where(PartnerAccountLink.merchant_id == merchant_id)).all()
    return {link.partner_id: link.external_merchant_ref for link in links}


def issuer_registry(db: Session) -> list[dict]:
    return [{"name": i.name, "tax_identifier": i.tax_identifier, "partner_id": i.partner_id}
            for i in db.scalars(select(KnownIssuer)).all()]


def get_batch_for_merchant(db: Session, merchant_id: int, batch_id: int) -> ImportBatch:
    batch = db.get(ImportBatch, batch_id)
    if batch is None or batch.merchant_id != merchant_id:
        raise NotFound("Import not found")
    return batch


def _row(batch_id: int, idx: int, record_type: str, raw: dict, normalized: dict, errors: list,
         warnings: list) -> ImportRow:
    return ImportRow(batch_id=batch_id, row_index=idx, record_type=record_type, raw=raw, normalized=normalized,
                     errors=errors, warnings=warnings, status="invalid" if errors else "valid")


# ------------------------------------------------------------------ file imports
def detect_source_kind(content: bytes, ext: str) -> str:
    """Pick the parser from the file itself: scans and photos go to the document extractor,
    spreadsheets to the export parser whose required columns they carry."""
    if ext in ("pdf", "png", "jpg"):
        return "document"
    rows = read_csv(content) if ext == "csv" else read_xlsx(content)
    header = list(rows[0].keys()) if rows else []
    if header and not missing_columns(header, DELIVERY_REQUIRED):
        return "delivery_export"
    if header and not missing_columns(header, SUPPLIER_REQUIRED):
        return "supplier_export"
    raise ValidationFailed("This spreadsheet is not a courier or supplier export we can read. "
                           "Upload a photo or PDF of the document instead, or the export file from your partner.",
                           code="unrecognised_spreadsheet")


def create_file_import(db: Session, *, actor_user_id: int, merchant_id: int, content: bytes, filename: str,
                       source_kind: str, extractor: DocumentExtractor) -> ImportBatch:
    if source_kind not in FILE_SOURCE_KINDS and source_kind != AUTO_SOURCE_KIND:
        raise ValidationFailed(f"source_kind must be one of {sorted(FILE_SOURCE_KINDS | {AUTO_SOURCE_KIND})}")
    check_size(content)
    fname = safe_filename(filename)
    mime, ext = sniff(content, fname)
    if source_kind == AUTO_SOURCE_KIND:
        source_kind = detect_source_kind(content, ext)
    if source_kind == "document" and ext not in ("pdf", "png", "jpg"):
        raise ValidationFailed("Documents must be PDF, PNG or JPEG; use delivery/supplier export for CSV/XLSX")
    if source_kind != "document" and ext not in ("csv", "xlsx"):
        raise ValidationFailed("Exports must be CSV or XLSX; use source_kind=document for scans")
    if ext == "pdf":
        from app.core.config import get_settings

        if count_pdf_pages(content) > get_settings().max_pdf_pages:
            raise ValidationFailed("PDF has too many pages for the demo extraction limit")
    sha = sha256_hex(content)

    existing_doc = db.scalar(select(Document).where(Document.merchant_id == merchant_id, Document.sha256 == sha))
    original = None
    if existing_doc is not None:
        # Only a confirmed import makes a file a duplicate (D38): an upload that was cancelled, failed or
        # never confirmed posted nothing, so the stored file is simply read again below.
        original = db.scalar(select(ImportBatch).where(ImportBatch.document_id == existing_doc.id,
                                                       ImportBatch.status == "confirmed")
                             .order_by(ImportBatch.id))
    if existing_doc is not None and original is not None:
        batch = ImportBatch(merchant_id=merchant_id, source_kind=source_kind, document_id=existing_doc.id,
                            status="duplicate", content_hash=sha, created_by_user_id=actor_user_id,
                            duplicate_of_batch_id=original.id,
                            summary={"message": "Identical file already uploaded; nothing will be posted. "
                                                "Repeated copies never increase confidence."})
        db.add(batch)
        db.flush()
        raise_flag(db, merchant_id=merchant_id, rule_code="DUPLICATE_DOCUMENT",
                   explanation=f"File {fname} is byte-identical to a previous upload (SHA-256 {sha[:12]}…). "
                               "The copy was not posted; no amounts are double counted.",
                   dedup_key=f"DUPDOC:{batch.id}", batch_id=batch.id,
                   details={"sha256": sha, "original_batch_id": batch.duplicate_of_batch_id})
        audit(db, actor_user_id=actor_user_id, action="import.duplicate_file", entity_type="import_batch",
              entity_id=batch.id, merchant_id=merchant_id, meta={"sha256": sha})
        return batch

    if existing_doc is not None:
        doc = existing_doc
        for stale in db.scalars(select(ImportBatch).where(ImportBatch.document_id == doc.id,
                                                          ImportBatch.status == "parsed")).all():
            stale.status = "cancelled"
            audit(db, actor_user_id=actor_user_id, action="import.superseded", entity_type="import_batch",
                  entity_id=stale.id, merchant_id=merchant_id, meta={"reason": "same file uploaded again"})
    else:
        key = store(merchant_id, sha, ext, content)
        doc = Document(merchant_id=merchant_id, storage_key=key, original_filename=fname, mime_type=mime,
                       size_bytes=len(content), sha256=sha, declared_source_kind=source_kind)
        db.add(doc)
        db.flush()
    batch = ImportBatch(merchant_id=merchant_id, source_kind=source_kind, document_id=doc.id, status="parsed",
                        content_hash=sha, created_by_user_id=actor_user_id)
    db.add(batch)
    db.flush()

    if source_kind == "document":
        _parse_document(db, batch, doc, content, mime, extractor, merchant_id)
    else:
        _parse_export(db, batch, content, ext, source_kind, merchant_id)
    audit(db, actor_user_id=actor_user_id, action="import.uploaded", entity_type="import_batch", entity_id=batch.id,
          merchant_id=merchant_id, meta={"source_kind": source_kind, "sha256": sha, "status": batch.status})
    return batch


def _parse_export(db: Session, batch: ImportBatch, content: bytes, ext: str, source_kind: str, merchant_id: int):
    rows = read_csv(content) if ext == "csv" else read_xlsx(content)
    required = DELIVERY_REQUIRED if source_kind == "delivery_export" else SUPPLIER_REQUIRED
    missing = missing_columns(list(rows[0].keys()), required)
    if missing:
        batch.status = "failed"
        batch.summary = {"errors": [f"Missing required column(s): {', '.join(missing)}"]}
        return
    known = set(db.scalars(select(Partner.id)).all())
    ctx = RowContext(today=today(), known_providers=known, account_refs=account_refs(db, merchant_id))
    providers = set()
    for i, raw in enumerate(rows):
        if source_kind == "delivery_export":
            norm, errs, warns = validate_delivery_row(raw, ctx)
            db.add(_row(batch.id, i, "delivery_parcel", raw, norm, errs, warns))
        else:
            norm, errs, warns = validate_supplier_row(raw, ctx)
            db.add(_row(batch.id, i, "supplier_row", raw, norm, errs, warns))
        if norm.get("provider_id"):
            providers.add(norm["provider_id"])
    batch.provider_id = ",".join(sorted(providers))[:60] or None
    db.flush()
    _summarize(db, batch)


def _parse_document(db: Session, batch: ImportBatch, doc: Document, content: bytes, mime: str,
                    extractor: DocumentExtractor, merchant_id: int):
    outcome = extractor.extract(content, mime)
    merchant = db.get(Merchant, merchant_id)
    refs = [merchant.public_ref, *account_refs(db, merchant_id).values()]
    plan = plan_document(outcome.result, registry=issuer_registry(db), doc_sha=doc.sha256, today=today(),
                         merchant_refs=refs)
    batch.extraction_provider = outcome.provider
    batch.extraction_payload = outcome.result.model_dump()
    batch.header = {
        "document_type": plan.document_type,
        "is_mock_extraction": outcome.is_mock,
        "extraction_notes": outcome.notes,
        "issuer": (None if plan.issuer is None else {
            "name_extracted": outcome.result.issuer_name, "identifier_extracted": outcome.result.issuer_identifier,
            "registry_match": plan.issuer.registry_match, "registry_name": plan.issuer.registry_name,
            "namespace": plan.issuer.namespace, "identifiable": plan.issuer.identifiable}),
        "stamp_visible": outcome.result.stamp_visible,
        "payment_status": outcome.result.payment_status,
        "checks": plan.checks,
        "warnings": plan.warnings,
        "line_items": plan.line_items,
        "attestation": plan.attestation,
        "merchant_reference_mismatch": plan.merchant_ref_mismatch,
        "extraction_quality": plan.extraction_quality,
    }
    for i, r in enumerate(plan.rows):
        db.add(_row(batch.id, i, r["record_type"], r["raw"], r["normalized"], r["errors"], r["warnings"]))
    db.flush()
    _summarize(db, batch)


def _summarize(db: Session, batch: ImportBatch) -> None:
    rows = db.scalars(select(ImportRow).where(ImportRow.batch_id == batch.id)).all()
    batch.summary = {**(batch.summary or {}),
                     "rows": len(rows), "valid_rows": sum(r.status == "valid" for r in rows),
                     "invalid_rows": sum(r.status == "invalid" for r in rows),
                     "excluded_rows": sum(r.status == "excluded" for r in rows)}


# ------------------------------------------------------------------ partner imports
def validate_consent(db: Session, merchant_id: int, partner: Partner, consent_id: int, date_from: date,
                     date_to: date) -> Consent:
    consent = db.get(Consent, consent_id)
    if consent is None or consent.merchant_id != merchant_id:
        raise NotFound("Consent not found")
    if consent.partner_id != partner.id:
        raise Forbidden("Consent does not cover this partner")
    if consent.revoked_at is not None:
        raise Forbidden("Consent has been revoked; retrieval refused", code="consent_revoked")
    if consent.expires_at <= utcnow():
        raise Forbidden("Consent has expired; retrieval refused", code="consent_expired")
    expected_scope = "delivery_history" if partner.kind == "delivery" else "supplier_invoices"
    if consent.scope != expected_scope:
        raise Forbidden(f"Consent scope {consent.scope!r} does not allow {expected_scope}")
    if date_from < consent.date_from or date_to > consent.date_to:
        raise Forbidden("Requested period is outside the consented date range")
    return consent


def create_partner_import(db: Session, *, actor_user_id: int, merchant_id: int, partner_id: str,
                          consent_id: int, date_from: date, date_to: date) -> ImportBatch:
    partner = db.get(Partner, partner_id)
    if partner is None:
        raise NotFound("Partner not found")
    consent = validate_consent(db, merchant_id, partner, consent_id, date_from, date_to)
    link = db.scalar(select(PartnerAccountLink).where(PartnerAccountLink.merchant_id == merchant_id,
                                                      PartnerAccountLink.partner_id == partner_id))
    if link is None:
        raise Forbidden("No linked partner account for this merchant")
    adapter = get_adapter(partner)  # raises for live/disabled adapters
    batch = ImportBatch(merchant_id=merchant_id, source_kind=f"partner_{partner.kind}", provider_id=partner.id,
                        consent_id=consent.id, status="parsed", period_from=date_from, period_to=date_to,
                        simulated=bool(getattr(adapter, "simulated", True)), created_by_user_id=actor_user_id)
    db.add(batch)
    db.flush()
    idx = 0
    periods = []
    rejected_total = 0

    def fetch_all(method):
        nonlocal rejected_total
        cursor, pages = None, 0
        while True:
            page = method(link.external_merchant_ref, date_from, date_to, cursor=cursor, limit=200)
            pages += 1
            yield page
            rejected_total += len(page.rejected)
            cursor = page.next_cursor
            if not cursor or pages > 1000:
                break

    if partner.kind == "delivery":
        for page in fetch_all(adapter.get_delivery_history):
            periods.append(page.period.model_dump(mode="json"))
            for r in page.records:
                db.add(_row(batch.id, idx, "delivery_parcel", {"source": "partner_api"},
                            r.model_dump(mode="json"), [], []))
                idx += 1
            for rj in page.rejected:
                db.add(_row(batch.id, idx, "delivery_parcel", rj.model_dump(), {},
                            [{"field": "record", "code": "malformed_partner_record", "message": rj.error}], []))
                idx += 1
        for page in fetch_all(adapter.get_delivery_settlements):
            for r in page.records:
                db.add(_row(batch.id, idx, "delivery_settlement", {"source": "partner_api"},
                            r.model_dump(mode="json"), [], []))
                idx += 1
            for rj in page.rejected:
                db.add(_row(batch.id, idx, "delivery_settlement", rj.model_dump(), {},
                            [{"field": "record", "code": "malformed_partner_record", "message": rj.error}], []))
                idx += 1
    else:
        for page in fetch_all(adapter.get_supplier_invoices):
            periods.append(page.period.model_dump(mode="json"))
            for r in page.records:
                db.add(_row(batch.id, idx, "supplier_invoice", {"source": "partner_api"},
                            r.model_dump(mode="json"), [], []))
                idx += 1
            for rj in page.rejected:
                db.add(_row(batch.id, idx, "supplier_invoice", rj.model_dump(), {},
                            [{"field": "record", "code": "malformed_partner_record", "message": rj.error}], []))
                idx += 1
    batch.header = {"partner": partner.display_name, "simulated": batch.simulated,
                    "period_completeness": periods[0] if periods else None,
                    "label": "SIMULATED partner data via mock Python adapter (not a live integration)"}
    db.flush()
    _summarize(db, batch)
    audit(db, actor_user_id=actor_user_id, action="import.partner_retrieved", entity_type="import_batch",
          entity_id=batch.id, merchant_id=merchant_id,
          meta={"partner_id": partner_id, "consent_id": consent_id, "from": str(date_from), "to": str(date_to),
                "rows": idx, "rejected": rejected_total})
    return batch


# ------------------------------------------------------------------ review / correction
def patch_row(db: Session, *, actor_user_id: int, batch: ImportBatch, row_id: int, changes: dict,
              exclude: bool | None) -> ImportRow:
    if batch.status != "parsed":
        raise Conflict(f"Import is {batch.status}; rows can no longer be edited")
    row = db.get(ImportRow, row_id)
    if row is None or row.batch_id != batch.id:
        raise NotFound("Row not found")
    if exclude is not None:
        row.status = "excluded" if exclude else ("invalid" if row.errors else "valid")
    if changes:
        if batch.source_kind.startswith("partner_"):
            raise Forbidden("Partner connector records are read-only; exclude the row or raise a review instead")
        allowed = EDITABLE_FIELDS.get(row.record_type, set())
        bad = set(changes) - allowed
        if bad:
            raise ValidationFailed(f"Fields not editable for {row.record_type}: {sorted(bad)}")
        norm = dict(row.normalized)
        touched = set(changes)
        for k in changes:
            touched |= FIELD_ALIASES.get(k, set())

        def stale(item: dict) -> bool:
            f = str(item.get("field") or "")
            return f in touched or ("amount_millimes" in changes and f.endswith("].amount"))

        errors = [e for e in row.errors if not stale(e)]
        row.warnings = [w for w in (row.warnings or []) if not stale(w)]
        for k, v in changes.items():
            if k.endswith("_millimes"):
                try:
                    v = parse_millimes_field(v)
                except AmountParseError as exc:
                    errors.append({"field": k, "code": exc.code, "message": exc.message})
                    continue
                if v <= 0 and k in ("amount_millimes", "total_millimes"):
                    errors.append({"field": k, "code": "invalid", "message": "Amount must be positive"})
                    continue
            elif k.endswith("date") and v is not None:
                try:
                    d = date.fromisoformat(str(v))
                except ValueError:
                    errors.append({"field": k, "code": "invalid_date", "message": "Use YYYY-MM-DD"})
                    continue
                if d > today() and k != "due_date":
                    errors.append({"field": k, "code": "future_date", "message": "Date is in the future"})
                    continue
                v = d.isoformat()
            elif k == "kind" and v not in ("sale", "expense"):
                errors.append({"field": k, "code": "invalid", "message": "kind must be sale or expense"})
                continue
            elif k in NAME_FIELDS or k in ("description", "reference"):
                v = (str(v).strip() if v is not None else "")[:160] or None
            if v == norm.get(k):
                continue  # same value typed differently ("24" vs "24.000"): not a correction
            norm[k] = v
            if (k in VALUE_FIELDS or k in NAME_FIELDS) and k not in row.corrected_fields:
                row.corrected_fields = [*row.corrected_fields, k]
        row.normalized = norm
        row.errors = errors
        if row.status != "excluded":
            row.status = "invalid" if errors else "valid"
    db.flush()
    _summarize(db, batch)
    audit(db, actor_user_id=actor_user_id, action="import.row_corrected", entity_type="import_row", entity_id=row.id,
          merchant_id=batch.merchant_id, meta={"fields": sorted(changes or {}), "exclude": exclude})
    return row


def set_invoice_payment(db: Session, *, actor_user_id: int, batch: ImportBatch, status: str,
                        paid_date: str | None = None, amount_millimes: int | None = None) -> ImportBatch:
    """Record what the user says about an uploaded invoice's payment before confirmation (D39).

    paid / partial keep or create the document_payment row; unpaid leaves it out. A payment the
    document does not state, or a changed payment date/amount, is a correction: it is self-reported,
    never verified, and is downgraded by the evidence policy exactly like any other correction."""
    if batch.status != "parsed":
        raise Conflict(f"Import is {batch.status}; it can no longer be changed")
    if batch.source_kind != "document":
        raise ValidationFailed("Only uploaded invoices have a payment status")
    if status not in ("paid", "partial", "unpaid"):
        raise ValidationFailed("status must be paid, partial or unpaid")
    rows = db.scalars(select(ImportRow).where(ImportRow.batch_id == batch.id).order_by(ImportRow.row_index)).all()
    invoice = next((r for r in rows if r.record_type == "document_invoice"), None)
    if invoice is None:
        raise ValidationFailed("Only uploaded invoices have a payment status")
    payment = next((r for r in rows if r.record_type == "document_payment"), None)

    if status == "unpaid":
        if payment is not None:
            payment.status = "excluded"
    else:
        total = invoice.normalized.get("total_millimes")
        if not isinstance(total, int) or total <= 0:
            raise ValidationFailed("Enter the invoice amount first", code="total_missing")
        if status == "paid":
            amount = total
        else:
            try:
                amount = parse_millimes_field(amount_millimes)
            except AmountParseError as exc:
                raise ValidationFailed("Enter how much has been paid", code=exc.code) from None
            if amount <= 0 or amount >= total:
                raise ValidationFailed("For a partly paid invoice, the amount paid must be more than 0 and less "
                                       "than the invoice total", code="partial_amount")
        try:
            d = date.fromisoformat(str(paid_date))
        except ValueError:
            raise ValidationFailed("Enter the date it was paid", code="paid_date_missing") from None
        if d > today():
            raise ValidationFailed("The payment date is in the future", code="future_date")
        if payment is None:
            ref = invoice.normalized.get("reference")
            payment = _row(batch.id, max(r.row_index for r in rows) + 1, "document_payment",
                           {"source": "merchant_declared"},
                           {"invoice_reference": ref, "payment_ref": f"{ref}-PAYMENT", "paid_date": d.isoformat(),
                            "amount_millimes": amount, "namespace": invoice.normalized.get("namespace"),
                            "missing_noncritical": ["payment_reference"]}, [], [])
            payment.corrected_fields = ["paid_date", "amount_millimes"]
            db.add(payment)
        else:
            norm = dict(payment.normalized)
            corrected = list(payment.corrected_fields or [])
            for k, v in (("paid_date", d.isoformat()), ("amount_millimes", amount)):
                if norm.get(k) != v:
                    norm[k] = v
                    if k not in corrected:
                        corrected.append(k)
            payment.normalized = norm
            payment.corrected_fields = corrected
            payment.errors = [e for e in payment.errors if e.get("field") not in ("paid_date", "amount_millimes")]
            payment.status = "invalid" if payment.errors else "valid"
    batch.header = {**(batch.header or {}), "payment_status_declared": status}
    db.flush()
    _summarize(db, batch)
    audit(db, actor_user_id=actor_user_id, action="import.payment_status_set", entity_type="import_batch",
          entity_id=batch.id, merchant_id=batch.merchant_id, meta={"status": status})
    return batch


def cancel_batch(db: Session, *, actor_user_id: int, batch: ImportBatch) -> ImportBatch:
    if batch.status == "confirmed":
        raise Conflict("Confirmed imports cannot be cancelled; use review to exclude records")
    if batch.status == "parsed":
        batch.status = "cancelled"
        audit(db, actor_user_id=actor_user_id, action="import.cancelled", entity_type="import_batch",
              entity_id=batch.id, merchant_id=batch.merchant_id)
    return batch


# ------------------------------------------------------------------ confirmation
def confirm_batch(db: Session, *, actor_user_id: int, batch: ImportBatch, reviewed: bool) -> ImportBatch:
    if batch.status == "confirmed":
        return batch  # idempotent
    if batch.status != "parsed":
        raise Conflict(f"Import is {batch.status}; only parsed imports can be confirmed")
    if batch.source_kind == "document" and not reviewed:
        raise ValidationFailed("Review the extracted values and confirm with reviewed=true")
    if batch.document_id is not None:
        twin = db.scalar(select(ImportBatch.id).where(ImportBatch.document_id == batch.document_id,
                                                      ImportBatch.id != batch.id,
                                                      ImportBatch.status == "confirmed"))
        if twin is not None:
            raise Conflict(f"This file was already saved (import #{twin}); it is never counted twice",
                           code="already_confirmed")
    rows = db.scalars(select(ImportRow).where(ImportRow.batch_id == batch.id).order_by(ImportRow.row_index)).all()
    poster = Poster(db, batch.merchant_id, actor_user_id)
    extra: dict = {}
    flag_ids = rec.flag_import_problems(db, batch.merchant_id, batch.id, rows)
    valid = [r for r in rows if r.status == "valid"]

    if batch.source_kind in ("partner_delivery", "delivery_export"):
        extra = _confirm_delivery(db, poster, batch, valid)
    elif batch.source_kind in ("partner_supplier", "supplier_export"):
        extra = _confirm_supplier(db, poster, batch, valid)
    elif batch.source_kind == "document":
        extra = _confirm_document(db, poster, batch, valid, reviewed)

    flag_ids += poster.stats.flags
    flag_ids += run_portfolio_rules(db, batch.merchant_id)
    batch.status = "confirmed"
    batch.confirmed_at = utcnow()
    batch.summary = {**(batch.summary or {}), "posting": poster.stats.as_dict(), **extra,
                     "flags_raised": sorted(set(flag_ids)), "reviewed_by_merchant": reviewed}
    audit(db, actor_user_id=actor_user_id, action="import.confirmed", entity_type="import_batch", entity_id=batch.id,
          merchant_id=batch.merchant_id, meta={"posting": poster.stats.as_dict()})
    return batch


def _facts_for_export(row: ImportRow) -> EvidenceFacts:
    missing = [w["field"] for w in row.warnings if w.get("code") in ("unverified_merchant_ref", "missing_noncritical")]
    return EvidenceFacts(source_kind="uploaded_partner_export", missing_noncritical=missing,
                         amount_corrected_unverified=bool(set(row.corrected_fields) & VALUE_FIELDS))


def _src(batch: ImportBatch, row: ImportRow, facts: EvidenceFacts, **kw) -> SourceInfo:
    kind = "partner_api" if batch.source_kind.startswith("partner_") else facts.source_kind
    return SourceInfo(source_kind=kind, assessment=assess_evidence(facts), provider_id=row.normalized.get(
        "provider_id") or batch.provider_id, batch_id=batch.id, document_id=batch.document_id, row_id=row.id,
        simulated=batch.simulated or kind == "partner_api", **kw)


def _confirm_delivery(db: Session, poster: Poster, batch: ImportBatch, rows: list[ImportRow]) -> dict:
    partner = batch.source_kind == "partner_delivery"
    parcels = [r for r in rows if r.record_type == "delivery_parcel"]
    for r in parcels:
        facts = EvidenceFacts(source_kind="partner_api") if partner else _facts_for_export(r)
        rec.post_parcel(poster, r.normalized, _src(batch, r, facts))
    settlements: dict[tuple[str, str], dict] = {}
    if partner:
        for r in rows:
            if r.record_type == "delivery_settlement":
                rec.post_settlement(poster, r.normalized, _src(batch, r, EvidenceFacts(source_kind="partner_api")))
                settlements[(r.normalized["provider_id"], r.normalized["settlement_ref"])] = r.normalized
    else:
        grouped: dict[tuple[str, str], list[ImportRow]] = defaultdict(list)
        for r in parcels:
            if r.normalized.get("settlement_ref"):
                grouped[(r.normalized["provider_id"], r.normalized["settlement_ref"])].append(r)
        for (prov, ref), group in grouped.items():
            amounts = {g.normalized["settlement_millimes"] for g in group}
            dates = {g.normalized["settlement_date"] for g in group}
            if len(amounts) != 1 or len(dates) != 1:
                raise_flag(db, merchant_id=batch.merchant_id, rule_code="COD_SETTLEMENT_MISMATCH",
                           explanation=f"Payout {ref} has inconsistent amount/date across rows; not posted.",
                           dedup_key=f"CODINCONSISTENT:{batch.id}:{ref}", batch_id=batch.id)
                continue
            s = {"provider_id": prov, "settlement_ref": ref, "settlement_date": dates.pop(),
                 "settlement_millimes": amounts.pop(), "parcel_ids": [g.normalized["parcel_id"] for g in group]}
            rec.post_settlement(poster, s, _src(batch, group[0], _facts_for_export(group[0])))
            settlements[(prov, ref)] = s
    by_provider: dict[str, list[dict]] = defaultdict(list)
    for (prov, _), s in settlements.items():
        by_provider[prov].append(s)
    result: dict = {}
    for prov, items in by_provider.items():
        for k, v in rec.check_settlements(db, poster, prov, items, batch.id).items():
            result[k] = result.get(k, 0) + v
    if partner and batch.header.get("period_completeness"):
        p = batch.header["period_completeness"]
        db.add(CoveragePeriod(merchant_id=batch.merchant_id, scope="sales", level="source",
                              source_label=f"{batch.provider_id} (SIMULATED connector)",
                              date_from=date.fromisoformat(p["date_from"]), date_to=date.fromisoformat(p["date_to"]),
                              completeness=p["completeness"], basis=p.get("note") or "partner period metadata"))
    return result


def _confirm_supplier(db: Session, poster: Poster, batch: ImportBatch, rows: list[ImportRow]) -> dict:
    partner = batch.source_kind == "partner_supplier"
    if partner:
        for r in rows:
            src = _src(batch, r, EvidenceFacts(source_kind="partner_api"))
            rec.post_supplier_invoice(poster, r.normalized, src, src)
        p = batch.header.get("period_completeness")
        if p:
            for scope in ("expenses", "obligations"):
                db.add(CoveragePeriod(merchant_id=batch.merchant_id, scope=scope, level="source",
                                      source_label=f"{batch.provider_id} (SIMULATED connector)",
                                      date_from=date.fromisoformat(p["date_from"]),
                                      date_to=date.fromisoformat(p["date_to"]),
                                      completeness=p["completeness"], basis=p.get("note") or "partner metadata"))
        return {}
    grouped: dict[tuple[str, str], list[ImportRow]] = defaultdict(list)
    for r in rows:
        grouped[(r.normalized["provider_id"], r.normalized["invoice_id"])].append(r)
    reused = 0
    for (prov, inv_id), group in grouped.items():
        heads = {(g.normalized["invoice_date"], g.normalized["due_date"], g.normalized["total_millimes"]) for g in group}
        if len(heads) != 1:
            reused += 1
            raise_flag(db, merchant_id=batch.merchant_id, rule_code="SUSPICIOUS_REUSED_INVOICE_ID",
                       explanation=f"Invoice {inv_id} appears with different dates/totals in the same export; "
                                   "not posted pending review.",
                       dedup_key=f"REUSEDCSV:{batch.id}:{prov}:{inv_id}", batch_id=batch.id,
                       details={"variants": [list(h) for h in heads]})
            continue
        first = group[0].normalized
        inv = {"provider_id": prov, "invoice_id": inv_id, "invoice_date": first["invoice_date"],
               "due_date": first["due_date"], "total_millimes": first["total_millimes"],
               "payments": [g.normalized["payment"] for g in group if g.normalized.get("payment")]}
        src = _src(batch, group[0], _facts_for_export(group[0]))
        rec.post_supplier_invoice(poster, inv, src, src)
    return {"invoices_not_posted_reused_id": reused}


def _confirm_document(db: Session, poster: Poster, batch: ImportBatch, rows: list[ImportRow], reviewed: bool) -> dict:
    h = batch.header or {}
    issuer = h.get("issuer") or {}
    checks = h.get("checks") or {}
    doc_type = h.get("document_type")
    flags_open = False
    if checks.get("line_sum") == "mismatch":
        raise_flag(db, merchant_id=batch.merchant_id, rule_code="LINE_SUM_MISMATCH",
                   explanation="Extracted line amounts do not add up to the stated total; amounts need review.",
                   dedup_key=f"LINESUM:{batch.id}", batch_id=batch.id, details={"checks": checks})
        flags_open = True
    if h.get("merchant_reference_mismatch"):
        raise_flag(db, merchant_id=batch.merchant_id, rule_code="INCONSISTENT_MERCHANT_IDENTITY",
                   explanation="Document's customer reference does not match this merchant's known references.",
                   dedup_key=f"DOCMERCHANT:{batch.id}", batch_id=batch.id)
        flags_open = True
    if h.get("attestation"):
        att = h["attestation"]
        db.add(AggregateAttestation(merchant_id=batch.merchant_id, issuer=att.get("issuer_name") or "unknown",
                                    period_from=date.fromisoformat(att["document_date"]) if att.get("document_date") else today(),
                                    period_to=date.fromisoformat(att["document_date"]) if att.get("document_date") else today(),
                                    metrics={"stated_total_millimes": att.get("stated_total_millimes")},
                                    simulated=False, note="Aggregate statement from uploaded document; not expanded"))
    ledger_rows = [r for r in rows if r.record_type == "ledger_line"]
    refs = rec.ledger_refs([r.normalized for r in ledger_rows])
    for r, ref in zip(ledger_rows, refs, strict=True):
        facts = EvidenceFacts(source_kind="ledger_document", document_type="ledger", merchant_reviewed=reviewed,
                              amount_corrected_unverified=bool(set(r.corrected_fields) & VALUE_FIELDS))
        src = SourceInfo(source_kind="ledger_document", assessment=assess_evidence(facts), batch_id=batch.id,
                         document_id=batch.document_id, row_id=r.id,
                         extraction_quality=h.get("extraction_quality"))
        rec.post_ledger_line(poster, r.normalized, ref, src)

    name_corrected = any(set(r.corrected_fields) & NAME_FIELDS for r in rows)

    def doc_src(r: ImportRow) -> SourceInfo:
        facts = EvidenceFacts(
            source_kind="document", document_type=doc_type, stamp_visible=h.get("stamp_visible"),
            issuer_registry_match=bool(issuer.get("registry_match")) and not name_corrected,
            issuer_identifiable=bool(issuer.get("identifiable")),
            structure_checks_passed=checks.get("structure") == "passed", merchant_reviewed=reviewed,
            has_unresolved_flags=flags_open, missing_noncritical=list(r.normalized.get("missing_noncritical") or []),
            amount_corrected_unverified=bool(set(r.corrected_fields) & VALUE_FIELDS))
        return SourceInfo(source_kind="document", assessment=assess_evidence(facts), provider_id=issuer.get("namespace"),
                          batch_id=batch.id, document_id=batch.document_id, row_id=r.id,
                          extraction_quality=h.get("extraction_quality"),
                          review_status="pending_review" if flags_open else "accepted")

    invoice_row = next((r for r in rows if r.record_type == "document_invoice"), None)
    payment_row = next((r for r in rows if r.record_type == "document_payment"), None)
    if invoice_row:
        n = invoice_row.normalized
        ns = n.get("namespace") or f"document:{batch.content_hash[:16]}"
        inv = {"provider_id": ns, "invoice_id": n["reference"], "invoice_date": n["invoice_date"],
               "due_date": n.get("due_date"), "total_millimes": n["total_millimes"], "payments": []}
        if payment_row:
            p = payment_row.normalized
            inv["payments"] = [{"payment_ref": p["payment_ref"], "paid_date": p["paid_date"],
                                "amount_millimes": p["amount_millimes"]}]
        rec.post_supplier_invoice(poster, inv, doc_src(invoice_row), doc_src(payment_row or invoice_row))
    for r in rows:
        if r.record_type == "document_expense":
            n = r.normalized
            poster.post(EventSpec(kind="payment", category="operating_expense", flow="out",
                                  amount_millimes=n["amount_millimes"], event_date=date.fromisoformat(n["date"]),
                                  status="settled", namespace=n.get("namespace") or f"document:{batch.content_hash[:16]}",
                                  ref=n["reference"], description=(n.get("description") or "Receipt")[:120]),
                        doc_src(r))
    return {"document_type": doc_type}


def default_window(as_of: date | None = None) -> tuple[date, date]:
    """12 complete calendar months before the as-of month."""
    a = as_of or today()
    end = date(a.year, a.month, 1) - timedelta(days=1)
    start_month = (end.month - 12) % 12 + 1
    start_year = end.year - (1 if end.month < 12 else 0)
    return date(start_year, start_month, 1), end
