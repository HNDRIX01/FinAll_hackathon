"""Actors, merchant profiles, institutions, partners, consents, coverage and audit."""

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
from sqlalchemy import true as sa_true
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.core.time import utcnow


class Merchant(Base):
    __tablename__ = "merchants"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    # Pseudonymous identifier used in passports; no real identity data in the demo.
    public_ref: Mapped[str] = mapped_column(String(40), unique=True)
    display_name: Mapped[str] = mapped_column(String(120))
    sector: Mapped[str] = mapped_column(String(40))  # online_merchant, shop, artisan, farmer
    is_seasonal: Mapped[bool] = mapped_column(Boolean, default=False)
    timezone: Mapped[str] = mapped_column(String(40), default="Africa/Tunis")
    # Completeness review of expenses and known obligations (merchant-declared).
    expenses_complete_reviewed: Mapped[bool] = mapped_column(Boolean, default=False)
    obligations_complete_reviewed: Mapped[bool] = mapped_column(Boolean, default=False)
    completeness_reviewed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    completeness_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    simulated: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Institution(Base):
    __tablename__ = "institutions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)
    kind: Mapped[str] = mapped_column(String(40))  # bank, microfinance, fintech, leasing
    simulated: Mapped[bool] = mapped_column(Boolean, default=True)
    # Phase 2: only verified (mock-verified in the demo) partners may request assessments.
    verified: Mapped[bool] = mapped_column(Boolean, default=True, server_default=sa_true())
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(160), unique=True)
    password_hash: Mapped[str] = mapped_column(String(200))
    # merchant (the ordinary user; internal name kept), institution, reviewer,
    # analyst (financial analyst/admin), sponsor (campaign manager), demo_admin (demo operator)
    role: Mapped[str] = mapped_column(String(20))
    display_name: Mapped[str] = mapped_column(String(120))
    merchant_id: Mapped[int | None] = mapped_column(ForeignKey("merchants.id"), nullable=True)
    institution_id: Mapped[int | None] = mapped_column(ForeignKey("institutions.id"), nullable=True)
    sponsor_id: Mapped[int | None] = mapped_column(ForeignKey("sponsors.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class RecurringObligation(Base):
    """Known recurring obligations declared by the merchant (rent, loan installments,
    household outflows). Only those NOT already present in recorded cash outflows are
    added to the capacity formula, to avoid overlapping costs."""

    __tablename__ = "recurring_obligations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    merchant_id: Mapped[int] = mapped_column(ForeignKey("merchants.id"), index=True)
    label: Mapped[str] = mapped_column(String(120))
    category: Mapped[str] = mapped_column(String(40))  # rent, loan_installment, household, utilities, other
    monthly_amount_millimes: Mapped[int] = mapped_column(BigInteger)
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    included_in_recorded_outflows: Mapped[bool] = mapped_column(Boolean, default=False)
    basis: Mapped[str] = mapped_column(String(60), default="merchant_declaration")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class CoveragePeriod(Base):
    """Known completeness of records for a scope and period. Absence of events is not
    proof of zero activity unless a coverage period says the scope is complete."""

    __tablename__ = "coverage_periods"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    merchant_id: Mapped[int] = mapped_column(ForeignKey("merchants.id"), index=True)
    scope: Mapped[str] = mapped_column(String(20))  # sales, expenses, obligations
    level: Mapped[str] = mapped_column(String(20))  # merchant_review | source
    source_label: Mapped[str] = mapped_column(String(120))
    date_from: Mapped[date] = mapped_column(Date)
    date_to: Mapped[date] = mapped_column(Date)
    completeness: Mapped[str] = mapped_column(String(20))  # complete, partial, unknown
    basis: Mapped[str] = mapped_column(Text)
    reviewed_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Partner(Base):
    __tablename__ = "partners"

    id: Mapped[str] = mapped_column(String(60), primary_key=True)
    kind: Mapped[str] = mapped_column(String(20))  # delivery, supplier, agriculture
    display_name: Mapped[str] = mapped_column(String(120))
    adapter: Mapped[str] = mapped_column(String(60))
    environment: Mapped[str] = mapped_column(String(10), default="mock")  # mock | live
    live_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    description: Mapped[str] = mapped_column(Text, default="")


class KnownIssuer(Base):
    """Synthetic demo registry of commercial issuers, used for issuer checks on uploaded
    documents. A registry match is an issuer/structure check, not authentication."""

    __tablename__ = "known_issuers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(160))
    tax_identifier: Mapped[str] = mapped_column(String(40), unique=True)
    partner_id: Mapped[str | None] = mapped_column(ForeignKey("partners.id"), nullable=True)
    registry_source: Mapped[str] = mapped_column(String(80), default="synthetic_demo_registry")


class PartnerAccountLink(Base):
    """Server-owned mapping from a merchant to the partner's merchant reference.
    The client never supplies merchant_ref for partner retrieval."""

    __tablename__ = "partner_account_links"
    __table_args__ = (UniqueConstraint("merchant_id", "partner_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    merchant_id: Mapped[int] = mapped_column(ForeignKey("merchants.id"), index=True)
    partner_id: Mapped[str] = mapped_column(ForeignKey("partners.id"))
    external_merchant_ref: Mapped[str] = mapped_column(String(60))


class Consent(Base):
    __tablename__ = "consents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    merchant_id: Mapped[int] = mapped_column(ForeignKey("merchants.id"), index=True)
    partner_id: Mapped[str] = mapped_column(ForeignKey("partners.id"))
    scope: Mapped[str] = mapped_column(String(40))  # delivery_history, supplier_invoices, attestation
    purpose: Mapped[str] = mapped_column(String(200))
    date_from: Mapped[date] = mapped_column(Date)
    date_to: Mapped[date] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class AuditEvent(Base):
    __tablename__ = "audit_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    actor_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    merchant_id: Mapped[int | None] = mapped_column(ForeignKey("merchants.id"), nullable=True, index=True)
    action: Mapped[str] = mapped_column(String(80))
    entity_type: Mapped[str] = mapped_column(String(60))
    entity_id: Mapped[str] = mapped_column(String(60))
    meta: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
