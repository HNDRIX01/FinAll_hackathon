"""Phase 2 SIMULATED savings goals (compte épargne demo): own principal only, no interest."""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import BigInteger, Boolean, Date, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.core.time import utcnow


class SavingsGoal(Base):
    __tablename__ = "savings_goals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("wallet_accounts.id"))
    purpose: Mapped[str] = mapped_column(String(120), default="")
    monthly_target_millimes: Mapped[int] = mapped_column(BigInteger)
    duration_months: Mapped[int] = mapped_column(Integer)
    start_date: Mapped[date] = mapped_column(Date)  # Africa/Tunis anchor for monthly periods
    status: Mapped[str] = mapped_column(String(20), default="active")  # active | paused | completed | closed
    affordability_confirmed: Mapped[bool] = mapped_column(Boolean, default=False)
    balance_millimes: Mapped[int] = mapped_column(BigInteger, default=0)  # own principal held in savings
    qualifying_months: Mapped[int] = mapped_column(Integer, default=0)
    current_streak: Mapped[int] = mapped_column(Integer, default=0)
    matched_high_water_millimes: Mapped[int] = mapped_column(BigInteger, default=0)
    matched_total_millimes: Mapped[int] = mapped_column(BigInteger, default=0)
    journey_user_mission_id: Mapped[int | None] = mapped_column(ForeignKey("user_missions.id"), nullable=True)
    match_user_mission_id: Mapped[int | None] = mapped_column(ForeignKey("user_missions.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class SavingsMovement(Base):
    """deposit / withdrawal of own principal, or pause / resume markers (amount 0)."""

    __tablename__ = "savings_movements"
    __table_args__ = (UniqueConstraint("goal_id", "idempotency_key"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    goal_id: Mapped[int] = mapped_column(ForeignKey("savings_goals.id"), index=True)
    kind: Mapped[str] = mapped_column(String(20))
    amount_millimes: Mapped[int] = mapped_column(BigInteger, default=0)
    idempotency_key: Mapped[str | None] = mapped_column(String(80), nullable=True)
    payload_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    balance_after_millimes: Mapped[int] = mapped_column(BigInteger)
    created_at: Mapped[datetime] = mapped_column(DateTime)  # demo clock
    local_date: Mapped[date] = mapped_column(Date)


class SavingsPeriod(Base):
    """A closed monthly period (closed only on/after its boundary; never silently reopened)."""

    __tablename__ = "savings_periods"
    __table_args__ = (UniqueConstraint("goal_id", "period_index"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    goal_id: Mapped[int] = mapped_column(ForeignKey("savings_goals.id"), index=True)
    period_index: Mapped[int] = mapped_column(Integer)
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)  # exclusive boundary
    deposits_millimes: Mapped[int] = mapped_column(BigInteger, default=0)
    withdrawals_millimes: Mapped[int] = mapped_column(BigInteger, default=0)
    net_own_millimes: Mapped[int] = mapped_column(BigInteger, default=0)
    opening_principal_millimes: Mapped[int] = mapped_column(BigInteger, default=0)
    closing_principal_millimes: Mapped[int] = mapped_column(BigInteger, default=0)
    retained_principal_millimes: Mapped[int] = mapped_column(BigInteger, default=0)
    paused: Mapped[bool] = mapped_column(Boolean, default=False)
    qualified: Mapped[bool] = mapped_column(Boolean, default=False)
    milestone: Mapped[int | None] = mapped_column(Integer, nullable=True)
    match_millimes: Mapped[int] = mapped_column(BigInteger, default=0)
    reason: Mapped[str] = mapped_column(Text, default="")
    closed_at: Mapped[datetime] = mapped_column(DateTime)
