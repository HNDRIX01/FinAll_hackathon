"""Phase 2 access separation: partner access requests (consent) and analyst access cases."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.core.time import utcnow


class AccessRequest(Base):
    """A verified institution asks a named applicant for a scoped, time-limited assessment.

    pending -> approved | declined | expired;  approved -> revoked | expired.
    Only the applicant decides. Approval generates an immutable snapshot and a ShareGrant
    carrying the approved scope; no report exists before approval."""

    __tablename__ = "access_requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    institution_id: Mapped[int] = mapped_column(ForeignKey("institutions.id"), index=True)
    merchant_id: Mapped[int] = mapped_column(ForeignKey("merchants.id"), index=True)
    requested_by_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    purpose: Mapped[str] = mapped_column(Text)
    scope: Mapped[str] = mapped_column(String(80))  # comma-separated allowlisted scope items
    duration_days: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(20), default="pending")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    # A pending request lapses if the applicant never answers.
    respond_by: Mapped[datetime] = mapped_column(DateTime)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    decided_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    decision_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    snapshot_id: Mapped[int | None] = mapped_column(ForeignKey("assessment_snapshots.id"), nullable=True)
    grant_id: Mapped[int | None] = mapped_column(ForeignKey("share_grants.id"), nullable=True)


class AnalystAccessCase(Base):
    """Purpose-bound, time-limited authorization for an analyst to inspect one applicant."""

    __tablename__ = "analyst_access_cases"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    analyst_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    merchant_id: Mapped[int] = mapped_column(ForeignKey("merchants.id"), index=True)
    purpose_code: Mapped[str] = mapped_column(String(40))
    justification: Mapped[str] = mapped_column(Text)
    opened_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
