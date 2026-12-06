"""Partners, consents, imports (files and connectors), ledger entries, simulated payments.
Merchant identity always comes from the authenticated token."""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from pydantic import Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.base import InModel
from app.api.serializers import batch_out, consent_out, event_out, payment_out, row_out
from app.core.audit import audit
from app.core.config import get_settings
from app.core.database import get_db
from app.core.deps import Actor, require_merchant
from app.core.errors import NotFound, ValidationFailed
from app.core.time import today, utcnow
from app.models import (
    AppPayment,
    Consent,
    ImportBatch,
    ImportRow,
    Partner,
    PartnerAccountLink,
)
from app.services.evidence.policy import EvidenceFacts, assess_evidence
from app.services.evidence.posting import EventSpec, Poster, SourceInfo
from app.services.extraction.providers import get_extractor
from app.services.ingestion import importer
from app.services.payments import simulator

router = APIRouter()


# ------------------------------------------------------------------ partners & consents
@router.get("/partners")
def list_partners(actor: Actor = Depends(require_merchant), db: Session = Depends(get_db)) -> list[dict]:
    links = {link.partner_id: link for link in db.scalars(
        select(PartnerAccountLink).where(PartnerAccountLink.merchant_id == actor.merchant_id)).all()}
    out = []
    for p in db.scalars(select(Partner).order_by(Partner.id)).all():
        out.append({"id": p.id, "kind": p.kind, "display_name": p.display_name, "adapter": p.adapter,
                    "environment": p.environment, "connector_available": p.adapter.startswith("mock_"),
                    "linked_account": p.id in links, "description": p.description,
                    "label": "SIMULATED partner" if p.environment == "mock" else "live (disabled)"})
    return out


class ConsentIn(InModel):
    partner_id: str
    scope: Literal["delivery_history", "supplier_invoices"]
    purpose: str = Field(min_length=3, max_length=200)
    date_from: date
    date_to: date
    expires_in_days: int = Field(30, ge=1, le=365)


@router.post("/consents", status_code=201)
def create_consent(body: ConsentIn, actor: Actor = Depends(require_merchant), db: Session = Depends(get_db)) -> dict:
    partner = db.get(Partner, body.partner_id)
    if partner is None:
        raise NotFound("Partner not found")
    if body.date_from > body.date_to or (body.date_to - body.date_from).days > 731:
        raise ValidationFailed("Consent date range must be ordered and at most 731 days")
    c = Consent(merchant_id=actor.merchant_id, partner_id=partner.id, scope=body.scope, purpose=body.purpose,
                date_from=body.date_from, date_to=body.date_to,
                expires_at=utcnow() + timedelta(days=body.expires_in_days))
    db.add(c)
    db.flush()
    audit(db, actor_user_id=actor.id, action="consent.created", entity_type="consent", entity_id=c.id,
          merchant_id=actor.merchant_id, meta={"partner_id": partner.id, "scope": body.scope})
    db.commit()
    return consent_out(c)


@router.get("/consents")
def list_consents(actor: Actor = Depends(require_merchant), db: Session = Depends(get_db)) -> list[dict]:
    return [consent_out(c) for c in db.scalars(select(Consent).where(Consent.merchant_id == actor.merchant_id)
                                               .order_by(Consent.id.desc())).all()]


@router.delete("/consents/{consent_id}")
def revoke_consent(consent_id: int, actor: Actor = Depends(require_merchant), db: Session = Depends(get_db)) -> dict:
    c = db.get(Consent, consent_id)
    if c is None or c.merchant_id != actor.merchant_id:
        raise NotFound("Consent not found")
    if c.revoked_at is None:
        c.revoked_at = utcnow()
        audit(db, actor_user_id=actor.id, action="consent.revoked", entity_type="consent", entity_id=c.id,
              merchant_id=actor.merchant_id)
        db.commit()
    return consent_out(c)


# ------------------------------------------------------------------ imports
@router.post("/imports/files", status_code=201)
async def upload_file(
    file: UploadFile = File(...),
    source_kind: str = Form(...),
    actor: Actor = Depends(require_merchant),
    db: Session = Depends(get_db),
) -> dict:
    limit = get_settings().max_upload_bytes
    content = await file.read(limit + 1)
    batch = importer.create_file_import(db, actor_user_id=actor.id, merchant_id=actor.merchant_id, content=content,
                                        filename=file.filename or "upload", source_kind=source_kind,
                                        extractor=get_extractor())
    db.commit()
    return _batch_with_rows(db, batch, 0, 200)


class PartnerImportIn(InModel):
    partner_id: str
    consent_id: int
    date_from: date
    date_to: date


@router.post("/imports/partners", status_code=201)
def import_partner(body: PartnerImportIn, actor: Actor = Depends(require_merchant),
                   db: Session = Depends(get_db)) -> dict:
    batch = importer.create_partner_import(db, actor_user_id=actor.id, merchant_id=actor.merchant_id,
                                           partner_id=body.partner_id, consent_id=body.consent_id,
                                           date_from=body.date_from, date_to=body.date_to)
    db.commit()
    return _batch_with_rows(db, batch, 0, 50)


def _batch_with_rows(db: Session, batch: ImportBatch, offset: int, limit: int, only_problems: bool = False) -> dict:
    q = select(ImportRow).where(ImportRow.batch_id == batch.id)
    if only_problems:
        q = q.where(ImportRow.status != "valid")
    total = db.scalar(select(func.count()).select_from(q.subquery()))
    rows = db.scalars(q.order_by(ImportRow.row_index).offset(offset).limit(limit)).all()
    return batch_out(batch, rows, total)


@router.get("/imports")
def list_imports(actor: Actor = Depends(require_merchant), db: Session = Depends(get_db)) -> list[dict]:
    return [batch_out(b) for b in db.scalars(select(ImportBatch).where(ImportBatch.merchant_id == actor.merchant_id)
                                             .order_by(ImportBatch.id.desc())).all()]


@router.get("/imports/{batch_id}")
def get_import(batch_id: int, offset: int = Query(0, ge=0), limit: int = Query(200, ge=1, le=1000),
               only_problems: bool = False, actor: Actor = Depends(require_merchant),
               db: Session = Depends(get_db)) -> dict:
    batch = importer.get_batch_for_merchant(db, actor.merchant_id, batch_id)
    return _batch_with_rows(db, batch, offset, limit, only_problems)


class RowPatchIn(InModel):
    changes: dict[str, str | int | None] = {}
    exclude: bool | None = None


@router.patch("/imports/{batch_id}/rows/{row_id}")
def patch_row(batch_id: int, row_id: int, body: RowPatchIn, actor: Actor = Depends(require_merchant),
              db: Session = Depends(get_db)) -> dict:
    batch = importer.get_batch_for_merchant(db, actor.merchant_id, batch_id)
    row = importer.patch_row(db, actor_user_id=actor.id, batch=batch, row_id=row_id, changes=body.changes,
                             exclude=body.exclude)
    db.commit()
    return {"row": row_out(row), "summary": batch.summary}


class ConfirmIn(InModel):
    reviewed: bool = False


@router.post("/imports/{batch_id}/confirm")
def confirm_import(batch_id: int, body: ConfirmIn, actor: Actor = Depends(require_merchant),
                   db: Session = Depends(get_db)) -> dict:
    batch = importer.get_batch_for_merchant(db, actor.merchant_id, batch_id)
    importer.confirm_batch(db, actor_user_id=actor.id, batch=batch, reviewed=body.reviewed)
    db.commit()
    return batch_out(batch)


class PaymentStatusIn(InModel):
    status: Literal["paid", "partial", "unpaid"]
    paid_date: date | None = None
    amount_millimes: int | None = Field(None, gt=0, le=100_000_000)


@router.put("/imports/{batch_id}/payment")
def set_payment_status(batch_id: int, body: PaymentStatusIn, actor: Actor = Depends(require_merchant),
                       db: Session = Depends(get_db)) -> dict:
    batch = importer.get_batch_for_merchant(db, actor.merchant_id, batch_id)
    importer.set_invoice_payment(db, actor_user_id=actor.id, batch=batch, status=body.status,
                                 paid_date=body.paid_date.isoformat() if body.paid_date else None,
                                 amount_millimes=body.amount_millimes)
    db.commit()
    return _batch_with_rows(db, batch, 0, 200)


@router.post("/imports/{batch_id}/cancel")
def cancel_import(batch_id: int, actor: Actor = Depends(require_merchant), db: Session = Depends(get_db)) -> dict:
    batch = importer.get_batch_for_merchant(db, actor.merchant_id, batch_id)
    importer.cancel_batch(db, actor_user_id=actor.id, batch=batch)
    db.commit()
    return batch_out(batch)


# ------------------------------------------------------------------ manual ledger
class LedgerEntryIn(InModel):
    entry_date: date
    kind: Literal["sale", "expense"]
    amount_millimes: int = Field(gt=0, le=100_000_000)
    description: str = Field("", max_length=120)
    idempotency_key: str | None = Field(None, max_length=80)


@router.post("/ledger/entries", status_code=201)
def ledger_entry(body: LedgerEntryIn, actor: Actor = Depends(require_merchant), db: Session = Depends(get_db)) -> dict:
    if body.entry_date > today():
        raise ValidationFailed("entry_date cannot be in the future")
    ref = f"manual:{body.idempotency_key or uuid.uuid4().hex}"
    facts = EvidenceFacts(source_kind="manual_entry")
    src = SourceInfo(source_kind="manual_entry", assessment=assess_evidence(facts))
    poster = Poster(db, actor.merchant_id, actor.id)
    sale = body.kind == "sale"
    ev = poster.post(EventSpec(kind="sale" if sale else "payment", category="cash_sale" if sale else "operating_expense",
                               flow="in" if sale else "out", amount_millimes=body.amount_millimes,
                               event_date=body.entry_date, status="settled", namespace="manual", ref=ref,
                               description=f"Self-reported: {body.description}"[:120]), src)
    audit(db, actor_user_id=actor.id, action="ledger.manual_entry", entity_type="canonical_event", entity_id=ev.id,
          merchant_id=actor.merchant_id, meta={"kind": body.kind, "amount_millimes": body.amount_millimes})
    db.commit()
    return {"event": event_out(ev, ("manual_entry", "MANUAL_SELF_REPORTED")),
            "posting": poster.stats.as_dict(),
            "note": "Self-reported entry: 30% source confidence, not independently verified"}


# ------------------------------------------------------------------ simulated native payments
def _demo_enabled():
    if not get_settings().demo_mode:
        raise HTTPException(404, "Simulated payments are disabled outside synthetic demo mode")


class DemoPaymentIn(InModel):
    idempotency_key: str = Field(min_length=4, max_length=80)
    kind: Literal["sale", "own_account_transfer", "refund"]
    amount_millimes: int = Field(gt=0)
    counterparty_label: str = Field("Synthetic customer", max_length=80)
    outcome: Literal["settled", "pending", "failed"] = "settled"
    original_payment_id: int | None = None
    value_date: date | None = None


@router.post("/demo/payments", status_code=201, dependencies=[Depends(_demo_enabled)])
def demo_payment(body: DemoPaymentIn, actor: Actor = Depends(require_merchant), db: Session = Depends(get_db)) -> dict:
    payment, created = simulator.create_payment(
        db, actor_user_id=actor.id, merchant_id=actor.merchant_id, idempotency_key=body.idempotency_key,
        kind=body.kind, amount_millimes=body.amount_millimes, counterparty_label=body.counterparty_label,
        outcome=body.outcome, original_payment_id=body.original_payment_id, value_date=body.value_date)
    db.commit()
    return {**payment_out(payment), "created": created}


class CallbackIn(InModel):
    callback_id: str = Field(min_length=4, max_length=80)
    status: Literal["settled", "failed"]


@router.post("/demo/payments/{payment_id}/callback", dependencies=[Depends(_demo_enabled)])
def demo_callback(payment_id: int, body: CallbackIn, actor: Actor = Depends(require_merchant),
                  db: Session = Depends(get_db)) -> dict:
    payment = simulator.apply_callback(db, actor_user_id=actor.id, merchant_id=actor.merchant_id,
                                       payment_id=payment_id, callback_id=body.callback_id, status=body.status)
    db.commit()
    return payment_out(payment)


@router.get("/demo/payments", dependencies=[Depends(_demo_enabled)])
def list_payments(actor: Actor = Depends(require_merchant), db: Session = Depends(get_db)) -> dict:
    payments = db.scalars(select(AppPayment).where(AppPayment.merchant_id == actor.merchant_id)
                          .order_by(AppPayment.id.desc())).all()
    settled_in = sum(p.amount_millimes for p in payments if p.status == "settled" and p.direction == "in")
    settled_out = sum(p.amount_millimes for p in payments if p.status == "settled" and p.direction == "out")
    return {"payments": [payment_out(p) for p in payments],
            "demo_balance_millimes": settled_in - settled_out,
            "label": "SIMULATED balance of synthetic test funds; not a wallet or real money"}

