"""Phase 2 SIMULATED wallet: demo accounts, append-only transfers and the demo clock.

Synthetic funds only: not a bank account, e-money or payment rail. Amounts are integer
millimes (TND). Balances change only through the transfer service (atomic paired
debit/credit with a conditional `balance >= amount` update)."""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import BigInteger, Boolean, Date, DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.core.time import utcnow


class DemoClock(Base):
    """Single-row, monotonic offset applied to Phase 2 services only (demo mode)."""

    __tablename__ = "demo_clock"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    offset_seconds: Mapped[int] = mapped_column(BigInteger, default=0)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)


class WalletAccount(Base):
    __tablename__ = "wallet_accounts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    public_id: Mapped[str] = mapped_column(String(24), unique=True)  # shown on Receive
    display_name: Mapped[str] = mapped_column(String(120))
    # Server-managed business category: GROCERY, SUPPLIER, FOOD, UTILITY, PERSON, MERCHANT,
    # SPONSOR (reward pool), SYSTEM (demo funding source). Never taken from payer input.
    category: Mapped[str] = mapped_column(String(20))
    kind: Mapped[str] = mapped_column(String(20))  # user | directory | sponsor_pool | system
    owner_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, unique=True)
    merchant_id: Mapped[int | None] = mapped_column(ForeignKey("merchants.id"), nullable=True)
    sponsor_id: Mapped[int | None] = mapped_column(ForeignKey("sponsors.id"), nullable=True)
    # Demo directory attribute: a registered customer whose referenced payments are sales.
    verified_customer: Mapped[bool] = mapped_column(Boolean, default=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    discoverable: Mapped[bool] = mapped_column(Boolean, default=True)
    balance_millimes: Mapped[int] = mapped_column(BigInteger, default=0)
    # Issued cash rewards that were reversed but could not be recovered (never a negative balance).
    reward_reversal_due_millimes: Mapped[int] = mapped_column(BigInteger, default=0)
    simulated: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class WalletTransfer(Base):
    """Append-only settled transfer. Rejected requests leave no record and no effect."""

    __tablename__ = "wallet_transfers"
    __table_args__ = (UniqueConstraint("sender_account_id", "idempotency_key"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    public_ref: Mapped[str] = mapped_column(String(24), unique=True)
    sender_account_id: Mapped[int] = mapped_column(ForeignKey("wallet_accounts.id"), index=True)
    recipient_account_id: Mapped[int] = mapped_column(ForeignKey("wallet_accounts.id"), index=True)
    amount_millimes: Mapped[int] = mapped_column(BigInteger)
    # payment | opening_funds | demo_topup | reward_payout | reward_recovery | reversal
    kind: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20), default="settled")
    idempotency_key: Mapped[str] = mapped_column(String(80))
    payload_hash: Mapped[str] = mapped_column(String(64))
    reference: Mapped[str | None] = mapped_column(String(60), nullable=True)
    note: Mapped[str | None] = mapped_column(String(140), nullable=True)
    sender_category: Mapped[str] = mapped_column(String(20))
    recipient_category: Mapped[str] = mapped_column(String(20))
    # Server classification, e.g. grocery_purchase, food_purchase, supplier_payment, utility_bill,
    # p2p_transfer, customer_sale, demo_funding, sponsor_reward, reversal
    classification: Mapped[str] = mapped_column(String(30))
    reverses_transfer_id: Mapped[int | None] = mapped_column(ForeignKey("wallet_transfers.id"), nullable=True)
    reversed_amount_millimes: Mapped[int] = mapped_column(BigInteger, default=0)
    initiated_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime)  # demo clock (naive UTC)
    local_date: Mapped[date] = mapped_column(Date, index=True)  # Africa/Tunis calendar date
    sender_event_id: Mapped[int | None] = mapped_column(ForeignKey("canonical_events.id"), nullable=True)
    recipient_event_id: Mapped[int | None] = mapped_column(ForeignKey("canonical_events.id"), nullable=True)
    dispatch_status: Mapped[str] = mapped_column(String(20), default="pending")  # pending | processed
    dispatched_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    simulated: Mapped[bool] = mapped_column(Boolean, default=True)
