"""Reward ledger and campaign budget controls (SIMULATED sponsor funds).

* `issue_key` is unique: a reward component is created at most once per enrollment/milestone.
* Budget accounting is authoritative and changed only with conditional updates:
  reserve when earned (remaining = budget - reserved - issued >= amount), move reserved ->
  issued when paid, and reserved/issued -> released when cancelled or recovered.
* A reward that cannot be funded is recorded as `unfunded` (nobody is debited, nothing is promised).
* Cash is paid as a demo transfer from the campaign's sponsor pool account to the user's spendable
  balance. Rewards are never eligible for further rewards and are never operating revenue.
* Reversal: pending -> released; issued points -> reversed; issued cash -> recovered from the
  spendable balance only if available, otherwise `reversal_due` (no negative balance, savings
  untouched) and further cash rewards are blocked until resolved."""

from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.audit import audit
from app.models import Campaign, RewardLedger, User, WalletAccount
from app.services.wallet import bridge, transfers


def campaign_live(c: Campaign | None, now: datetime) -> bool:
    return c is not None and c.status == "active" and c.starts_at <= now < c.ends_at


def remaining_cash(c: Campaign) -> int:
    return c.budget_cash_millimes - c.reserved_cash_millimes - c.issued_cash_millimes


def _existing(db: Session, key: str) -> RewardLedger | None:
    return db.scalar(select(RewardLedger).where(RewardLedger.issue_key == key))


def _user_account(db: Session, user_id: int) -> WalletAccount:
    return transfers.ensure_user_account(db, db.get(User, user_id))


def issue_points(db: Session, *, user_id: int, campaign: Campaign | None, user_mission_id: int | None, key: str,
                 points: int, title: str, now: datetime, reason: str = "") -> RewardLedger:
    found = _existing(db, key)
    if found:
        return found
    ok = False
    if campaign_live(campaign, now):
        res = db.execute(update(Campaign)
                         .where(Campaign.id == campaign.id, Campaign.points_issued + points <= Campaign.points_budget)
                         .values(points_issued=Campaign.points_issued + points)
                         .execution_options(synchronize_session=False))
        ok = res.rowcount == 1
        db.expire(campaign)
    entry = RewardLedger(user_id=user_id, campaign_id=campaign.id if campaign else None,
                         user_mission_id=user_mission_id, issue_key=key, kind="points", points=points,
                         status="issued" if ok else "unfunded", title=title,
                         reason=reason if ok else "Campaign inactive or points budget exhausted",
                         created_at=now, issued_at=now if ok else None)
    db.add(entry)
    db.flush()
    return entry


def grant_cash(db: Session, *, user_id: int, campaign: Campaign | None, user_mission_id: int | None, key: str,
               amount: int, title: str, hold_hours: int, now: datetime, reason: str = "") -> RewardLedger:
    found = _existing(db, key)
    if found:
        return found
    acc = _user_account(db, user_id)
    entry = RewardLedger(user_id=user_id, campaign_id=campaign.id if campaign else None,
                         user_mission_id=user_mission_id, issue_key=key, kind="cash", cash_millimes=amount,
                         title=title, created_at=now, status="pending", reason=reason)
    if acc.reward_reversal_due_millimes > 0:
        entry.status, entry.reason = "blocked", "An earlier reward reversal is unresolved; cash rewards are paused"
    elif not campaign_live(campaign, now):
        entry.status, entry.reason = "unfunded", "Campaign is not active; no payout is promised"
    else:
        res = db.execute(update(Campaign)
                         .where(Campaign.id == campaign.id,
                                Campaign.budget_cash_millimes - Campaign.reserved_cash_millimes
                                - Campaign.issued_cash_millimes >= amount)
                         .values(reserved_cash_millimes=Campaign.reserved_cash_millimes + amount)
                         .execution_options(synchronize_session=False))
        db.expire(campaign)
        if res.rowcount != 1:
            entry.status, entry.reason = "unfunded", "Campaign budget exhausted; no payout is promised"
    db.add(entry)
    db.flush()
    if entry.status == "pending":
        if hold_hours > 0:
            entry.release_at = now + timedelta(hours=hold_hours)
            entry.reason = entry.reason or f"Held {hold_hours} h in case the payment is refunded"
        else:
            _payout(db, entry, campaign, now)
    audit(db, actor_user_id=None, action=f"reward.cash_{entry.status}", entity_type="reward_ledger",
          entity_id=entry.id, meta={"issue_key": key, "amount_millimes": amount, "simulated": True})
    return entry


def _payout(db: Session, entry: RewardLedger, campaign: Campaign, now: datetime) -> None:
    pool = db.get(WalletAccount, campaign.pool_account_id) if campaign.pool_account_id else None
    acc = _user_account(db, entry.user_id)
    if pool is None:
        _release_reservation(db, campaign, entry.cash_millimes)
        entry.status, entry.reason = "unfunded", "No funded sponsor pool account"
        return
    db.refresh(pool)
    if pool.balance_millimes < entry.cash_millimes:
        _release_reservation(db, campaign, entry.cash_millimes)
        entry.status, entry.reason = "unfunded", "Sponsor pool has insufficient demo funds"
        return
    t, _ = transfers.create_transfer(db, sender=pool, recipient_id=acc.id, amount_millimes=entry.cash_millimes,
                                     kind="reward_payout", idempotency_key=f"reward:{entry.issue_key}"[:80], now=now,
                                     reference=entry.title[:60], note="Simulated sponsor reward")
    bridge.post_canonical(db, t)  # canonical `incentive_reward` (not revenue); never mission-eligible
    t.dispatch_status, t.dispatched_at = "processed", now
    db.execute(update(Campaign).where(Campaign.id == campaign.id)
               .values(reserved_cash_millimes=Campaign.reserved_cash_millimes - entry.cash_millimes,
                       issued_cash_millimes=Campaign.issued_cash_millimes + entry.cash_millimes)
               .execution_options(synchronize_session=False))
    db.expire(campaign)
    entry.status, entry.issued_at, entry.payout_transfer_id = "issued", now, t.id
    entry.release_at = None
    db.flush()


def _release_reservation(db: Session, campaign: Campaign, amount: int) -> None:
    db.execute(update(Campaign).where(Campaign.id == campaign.id)
               .values(reserved_cash_millimes=Campaign.reserved_cash_millimes - amount,
                       released_cash_millimes=Campaign.released_cash_millimes + amount)
               .execution_options(synchronize_session=False))
    db.expire(campaign)


def release_due(db: Session, now: datetime, user_id: int | None = None) -> int:
    """Pay held cash rewards whose hold has elapsed (on-demand; no background scheduler)."""
    q = select(RewardLedger).where(RewardLedger.kind == "cash", RewardLedger.status == "pending",
                                   RewardLedger.release_at.is_not(None), RewardLedger.release_at <= now)
    if user_id is not None:
        q = q.where(RewardLedger.user_id == user_id)
    n = 0
    for entry in db.scalars(q.order_by(RewardLedger.id)).all():
        campaign = db.get(Campaign, entry.campaign_id)
        _payout(db, entry, campaign, now)
        n += 1
    return n


def reverse_rewards(db: Session, *, user_mission_id: int, now: datetime, reason: str) -> None:
    for entry in db.scalars(select(RewardLedger).where(RewardLedger.user_mission_id == user_mission_id)).all():
        reverse_entry(db, entry, now, reason)


def reverse_entry(db: Session, entry: RewardLedger, now: datetime, reason: str) -> None:
    campaign = db.get(Campaign, entry.campaign_id) if entry.campaign_id else None
    if entry.status in ("reversed", "reversal_due"):
        return
    if entry.kind == "points":
        if entry.status == "issued" and campaign:
            db.execute(update(Campaign).where(Campaign.id == campaign.id)
                       .values(points_reversed=Campaign.points_reversed + entry.points)
                       .execution_options(synchronize_session=False))
        entry.status = "reversed"
    elif entry.status == "pending":
        _release_reservation(db, campaign, entry.cash_millimes)
        entry.status = "reversed"
    elif entry.status == "issued":
        acc = _user_account(db, entry.user_id)
        db.refresh(acc)
        pool = db.get(WalletAccount, campaign.pool_account_id)
        if acc.balance_millimes >= entry.cash_millimes:
            t, _ = transfers.create_transfer(db, sender=acc, recipient_id=pool.id, amount_millimes=entry.cash_millimes,
                                             kind="reward_recovery", idempotency_key=f"recover:{entry.issue_key}"[:80],
                                             now=now, reference=entry.title[:60], note="Reward returned after refund")
            bridge.post_canonical(db, t)
            t.dispatch_status, t.dispatched_at = "processed", now
            db.execute(update(Campaign).where(Campaign.id == campaign.id)
                       .values(issued_cash_millimes=Campaign.issued_cash_millimes - entry.cash_millimes,
                               released_cash_millimes=Campaign.released_cash_millimes + entry.cash_millimes)
                       .execution_options(synchronize_session=False))
            entry.status = "reversed"
        else:
            # Never make the balance negative and never touch savings: record the amount due.
            db.execute(update(WalletAccount).where(WalletAccount.id == acc.id)
                       .values(reward_reversal_due_millimes=WalletAccount.reward_reversal_due_millimes
                               + entry.cash_millimes)
                       .execution_options(synchronize_session=False))
            db.expire(acc)
            entry.status = "reversal_due"
    else:  # unfunded / blocked: nothing was paid or reserved
        entry.status = "reversed"
    entry.reversed_at = now
    entry.reason = reason
    if campaign:
        db.expire(campaign)
    audit(db, actor_user_id=None, action="reward.reversed", entity_type="reward_ledger", entity_id=entry.id,
          meta={"issue_key": entry.issue_key, "status": entry.status, "reason": reason})
    db.flush()


def points_balance(db: Session, user_id: int) -> int:
    return int(db.scalar(select(func.coalesce(func.sum(RewardLedger.points), 0))
                         .where(RewardLedger.user_id == user_id, RewardLedger.kind == "points",
                                RewardLedger.status == "issued")) or 0)


def entry_out(e: RewardLedger) -> dict:
    return {"id": e.id, "kind": e.kind, "points": e.points if e.kind == "points" else None,
            "cash_millimes": e.cash_millimes if e.kind == "cash" else None, "status": e.status, "title": e.title,
            "reason": e.reason, "created_at": e.created_at.isoformat(timespec="seconds") + "Z",
            "issued_at": e.issued_at.isoformat(timespec="seconds") + "Z" if e.issued_at else None,
            "release_at": e.release_at.isoformat(timespec="seconds") + "Z" if e.release_at else None,
            "reversed_at": e.reversed_at.isoformat(timespec="seconds") + "Z" if e.reversed_at else None,
            "simulated": True}
