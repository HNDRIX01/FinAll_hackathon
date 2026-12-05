"""Phase 2 sponsors, campaigns, mission templates, enrollments and the reward ledger.

All sponsors, budgets and rewards are SIMULATED; no sponsor commitment is implied.
Points are integers with no cash value; cash rewards are integer millimes paid as demo
transfers from the sponsor pool account. Nothing here feeds the financial score."""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import JSON, BigInteger, Boolean, Date, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.core.time import utcnow


class Sponsor(Base):
    __tablename__ = "sponsors"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)
    kind: Mapped[str] = mapped_column(String(40))  # bank, payment_firm, supplier, ngo, other
    simulated: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Campaign(Base):
    """Budget accounting is authoritative: remaining = budget - reserved - issued.
    `released` records reserved or recovered cash returned to the budget."""

    __tablename__ = "campaigns"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    sponsor_id: Mapped[int] = mapped_column(ForeignKey("sponsors.id"), index=True)
    code: Mapped[str] = mapped_column(String(40), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(20), default="draft")  # draft | active | paused | ended
    starts_at: Mapped[datetime] = mapped_column(DateTime)
    ends_at: Mapped[datetime] = mapped_column(DateTime)
    budget_cash_millimes: Mapped[int] = mapped_column(BigInteger, default=0)
    reserved_cash_millimes: Mapped[int] = mapped_column(BigInteger, default=0)
    issued_cash_millimes: Mapped[int] = mapped_column(BigInteger, default=0)
    released_cash_millimes: Mapped[int] = mapped_column(BigInteger, default=0)
    points_budget: Mapped[int] = mapped_column(BigInteger, default=0)
    points_issued: Mapped[int] = mapped_column(BigInteger, default=0)
    points_reversed: Mapped[int] = mapped_column(BigInteger, default=0)
    stacking_allowed: Mapped[bool] = mapped_column(Boolean, default=True)
    target_audience: Mapped[str] = mapped_column(String(120), default="All demo users")
    pool_account_id: Mapped[int | None] = mapped_column(ForeignKey("wallet_accounts.id"), nullable=True)
    created_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class MissionTemplate(Base):
    __tablename__ = "mission_templates"
    __table_args__ = (UniqueConstraint("code", "version"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(40), index=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    title: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(Text)
    category: Mapped[str] = mapped_column(String(20))  # payments, merchant, savings, learning
    rule: Mapped[str] = mapped_column(String(40))  # known enum evaluated by the backend
    params: Mapped[dict] = mapped_column(JSON, default=dict)
    reward_points: Mapped[int] = mapped_column(Integer, default=0)
    reward_cash_millimes: Mapped[int] = mapped_column(BigInteger, default=0)
    cash_hold_hours: Mapped[int] = mapped_column(Integer, default=0)
    period: Mapped[str] = mapped_column(String(20))  # lifetime | window | per_goal | per_lesson
    auto_enroll: Mapped[bool] = mapped_column(Boolean, default=False)
    joinable: Mapped[bool] = mapped_column(Boolean, default=True)
    campaign_id: Mapped[int | None] = mapped_column(ForeignKey("campaigns.id"), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="active")  # active | paused
    terms: Mapped[str] = mapped_column(Text, default="")
    active_from: Mapped[date | None] = mapped_column(Date, nullable=True)
    active_to: Mapped[date | None] = mapped_column(Date, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class UserMission(Base):
    """Enrollment of one user in one template for one period (lifetime, window, goal, lesson)."""

    __tablename__ = "user_missions"
    __table_args__ = (UniqueConstraint("user_id", "template_id", "period_key"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    template_id: Mapped[int] = mapped_column(ForeignKey("mission_templates.id"))
    campaign_id: Mapped[int | None] = mapped_column(ForeignKey("campaigns.id"), nullable=True)
    period_key: Mapped[str] = mapped_column(String(40))
    # enrolled | in_progress | completed | reward_pending | issued | reversed | expired | paused
    status: Mapped[str] = mapped_column(String(20), default="enrolled")
    progress_count: Mapped[int] = mapped_column(Integer, default=0)
    progress_target: Mapped[int] = mapped_column(Integer, default=1)
    enrolled_at: Mapped[datetime] = mapped_column(DateTime)
    window_ends_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    meta: Mapped[dict] = mapped_column(JSON, default=dict)


class MissionEvent(Base):
    """Every settled candidate event seen by an enrollment (eligible or not, with reason)."""

    __tablename__ = "mission_events"
    __table_args__ = (UniqueConstraint("user_mission_id", "transfer_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_mission_id: Mapped[int] = mapped_column(ForeignKey("user_missions.id"), index=True)
    transfer_id: Mapped[int] = mapped_column(ForeignKey("wallet_transfers.id"))
    eligible: Mapped[bool] = mapped_column(Boolean)
    reason: Mapped[str] = mapped_column(String(60))
    day_key: Mapped[date] = mapped_column(Date)
    counterparty_account_id: Mapped[int] = mapped_column(Integer)
    amount_millimes: Mapped[int] = mapped_column(BigInteger)
    reversed: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class RewardLedger(Base):
    """One reward component (points or cash). `issue_key` is unique: a reward is never
    issued twice for the same enrollment/milestone, whatever the retries."""

    __tablename__ = "reward_ledger"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    campaign_id: Mapped[int | None] = mapped_column(ForeignKey("campaigns.id"), nullable=True)
    user_mission_id: Mapped[int | None] = mapped_column(ForeignKey("user_missions.id"), nullable=True)
    issue_key: Mapped[str] = mapped_column(String(120), unique=True)
    kind: Mapped[str] = mapped_column(String(10))  # points | cash
    points: Mapped[int] = mapped_column(Integer, default=0)
    cash_millimes: Mapped[int] = mapped_column(BigInteger, default=0)
    # issued | pending | unfunded | blocked | reversed | reversal_due
    status: Mapped[str] = mapped_column(String(20))
    title: Mapped[str] = mapped_column(String(160))
    reason: Mapped[str] = mapped_column(Text, default="")
    release_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    payout_transfer_id: Mapped[int | None] = mapped_column(ForeignKey("wallet_transfers.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime)
    issued_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    reversed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class LessonCompletion(Base):
    __tablename__ = "lesson_completions"
    __table_args__ = (UniqueConstraint("user_id", "lesson_code"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    lesson_code: Mapped[str] = mapped_column(String(40))
    correct_answers: Mapped[int] = mapped_column(Integer)
    completed_at: Mapped[datetime] = mapped_column(DateTime)
