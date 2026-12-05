"""Canonical financial history, evidence, obligations, native app payments."""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.core.time import utcnow


class Evidence(Base):
    """One piece of evidence. Confidence is assigned only by the backend policy;
    clients can never set it, nor set independently_verified."""

    __tablename__ = "evidence"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    merchant_id: Mapped[int] = mapped_column(ForeignKey("merchants.id"), index=True)
    batch_id: Mapped[int | None] = mapped_column(ForeignKey("import_batches.id"), nullable=True)
    document_id: Mapped[int | None] = mapped_column(ForeignKey("documents.id"), nullable=True)
    row_id: Mapped[int | None] = mapped_column(ForeignKey("import_rows.id"), nullable=True)
    app_payment_id: Mapped[int | None] = mapped_column(ForeignKey("app_payments.id"), nullable=True)
    provider_id: Mapped[str | None] = mapped_column(String(60), nullable=True)
    # app_settled, partner_api, uploaded_partner_export, stamped_document,
    # ordinary_document, handwritten_ledger, manual_entry
    source_kind: Mapped[str] = mapped_column(String(40))
    policy_version: Mapped[str] = mapped_column(String(40))
    tier_code: Mapped[str] = mapped_column(String(40))
    base_confidence: Mapped[int] = mapped_column(Integer)
    adjusted_confidence: Mapped[int | None] = mapped_column(Integer, nullable=True)
    penalties: Mapped[list] = mapped_column(JSON, default=list)
    reasons: Mapped[list] = mapped_column(JSON, default=list)
    independently_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    verification_method: Mapped[str] = mapped_column(String(120), default="none")
    extraction_quality: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    # accepted, pending_review, quarantined, rejected, duplicate
    review_status: Mapped[str] = mapped_column(String(20), default="accepted")
    simulated: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class CanonicalEvent(Base):
    """A normalized economic event (not necessarily cash). Amounts are nonnegative
    integer millimes with explicit flow. Cash-flow analytics use only settled cash events."""

    __tablename__ = "canonical_events"
    __table_args__ = (
        UniqueConstraint("merchant_id", "external_namespace", "external_ref", "kind"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    merchant_id: Mapped[int] = mapped_column(ForeignKey("merchants.id"), index=True)
    # sale, purchase_invoice, payment, fee, refund, transfer, liability, financing, adjustment
    kind: Mapped[str] = mapped_column(String(30))
    # e.g. cod_sale, cod_settlement, delivery_fee, supplier_payment, operating_expense,
    # app_sale, own_account_transfer, cash_sale, customer_refund
    category: Mapped[str] = mapped_column(String(40))
    flow: Mapped[str] = mapped_column(String(10))  # in, out, noncash
    amount_millimes: Mapped[int] = mapped_column(BigInteger)
    currency: Mapped[str] = mapped_column(String(3), default="TND")
    event_date: Mapped[date] = mapped_column(Date, index=True)
    # settled, pending, failed, documented, delivered, returned
    status: Mapped[str] = mapped_column(String(20))
    external_namespace: Mapped[str] = mapped_column(String(80))
    external_ref: Mapped[str] = mapped_column(String(120))
    settlement_ref: Mapped[str | None] = mapped_column(String(120), nullable=True)
    obligation_id: Mapped[int | None] = mapped_column(ForeignKey("obligations.id"), nullable=True)
    reverses_event_id: Mapped[int | None] = mapped_column(ForeignKey("canonical_events.id"), nullable=True)
    # accepted, pending_review, quarantined, duplicate, rejected
    canonical_state: Mapped[str] = mapped_column(String(20), default="accepted")
    classification_status: Mapped[str] = mapped_column(String(20), default="confirmed")  # confirmed, uncertain
    confidence: Mapped[int | None] = mapped_column(Integer, nullable=True)
    independently_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    merchant_confirmed: Mapped[bool] = mapped_column(Boolean, default=False)
    simulated: Mapped[bool] = mapped_column(Boolean, default=False)
    description: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)


class EventEvidence(Base):
    __tablename__ = "event_evidence"

    event_id: Mapped[int] = mapped_column(ForeignKey("canonical_events.id"), primary_key=True)
    evidence_id: Mapped[int] = mapped_column(ForeignKey("evidence.id"), primary_key=True)
    role: Mapped[str] = mapped_column(String(20), default="primary")  # primary, corroborating, conflicting


class Obligation(Base):
    """A documented payable (e.g. supplier invoice). An invoice is not a cash expense;
    payments are separate events allocated to the obligation."""

    __tablename__ = "obligations"
    __table_args__ = (UniqueConstraint("merchant_id", "counterparty_namespace", "reference"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    merchant_id: Mapped[int] = mapped_column(ForeignKey("merchants.id"), index=True)
    counterparty_namespace: Mapped[str] = mapped_column(String(80))
    reference: Mapped[str] = mapped_column(String(120))
    kind: Mapped[str] = mapped_column(String(30), default="supplier_invoice")
    issued_date: Mapped[date] = mapped_column(Date)
    due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    amount_due_millimes: Mapped[int] = mapped_column(BigInteger)
    canonical_state: Mapped[str] = mapped_column(String(20), default="accepted")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class PaymentAllocation(Base):
    __tablename__ = "payment_allocations"
    __table_args__ = (UniqueConstraint("obligation_id", "payment_event_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    obligation_id: Mapped[int] = mapped_column(ForeignKey("obligations.id"), index=True)
    payment_event_id: Mapped[int] = mapped_column(ForeignKey("canonical_events.id"))
    amount_millimes: Mapped[int] = mapped_column(BigInteger)
    paid_date: Mapped[date] = mapped_column(Date)


class AppPayment(Base):
    """SIMULATED in-app transaction (synthetic funds only, no real payment rail)."""

    __tablename__ = "app_payments"
    __table_args__ = (UniqueConstraint("merchant_id", "idempotency_key"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    merchant_id: Mapped[int] = mapped_column(ForeignKey("merchants.id"), index=True)
    idempotency_key: Mapped[str] = mapped_column(String(120))
    payload_hash: Mapped[str] = mapped_column(String(64))
    provider_event_id: Mapped[str] = mapped_column(String(80), unique=True)
    kind: Mapped[str] = mapped_column(String(30))  # sale, own_account_transfer, refund, financing, cashback
    direction: Mapped[str] = mapped_column(String(5))  # in, out
    amount_millimes: Mapped[int] = mapped_column(BigInteger)
    counterparty_label: Mapped[str] = mapped_column(String(80))
    status: Mapped[str] = mapped_column(String(20))  # initiated, pending, settled, failed
    original_payment_id: Mapped[int | None] = mapped_column(ForeignKey("app_payments.id"), nullable=True)
    value_date: Mapped[date] = mapped_column(Date)
    event_id: Mapped[int | None] = mapped_column(ForeignKey("canonical_events.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    settled_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class AppPaymentTransition(Base):
    __tablename__ = "app_payment_transitions"
    __table_args__ = (UniqueConstraint("payment_id", "callback_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    payment_id: Mapped[int] = mapped_column(ForeignKey("app_payments.id"), index=True)
    callback_id: Mapped[str] = mapped_column(String(80))
    from_status: Mapped[str] = mapped_column(String(20))
    to_status: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class AggregateAttestation(Base):
    """Issuer summary (totals for a period). Stored separately; never expanded into
    fabricated transaction lines."""

    __tablename__ = "aggregate_attestations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    merchant_id: Mapped[int] = mapped_column(ForeignKey("merchants.id"), index=True)
    issuer: Mapped[str] = mapped_column(String(120))
    partner_id: Mapped[str | None] = mapped_column(String(60), nullable=True)
    period_from: Mapped[date] = mapped_column(Date)
    period_to: Mapped[date] = mapped_column(Date)
    metrics: Mapped[dict] = mapped_column(JSON, default=dict)
    reconciliation: Mapped[dict] = mapped_column(JSON, default=dict)
    evidence_id: Mapped[int | None] = mapped_column(ForeignKey("evidence.id"), nullable=True)
    simulated: Mapped[bool] = mapped_column(Boolean, default=True)
    note: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
