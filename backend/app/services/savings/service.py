"""SIMULATED savings goals (compte épargne demo): atomic spendable <-> savings movements,
always-allowed withdrawals, on-demand period evaluation (no background scheduler).

Savings movements are internal asset movements: never income or expense, never canonical
economic events, never mission-eligible payments. Rewards are credited to the spendable
wallet and are not qualifying principal."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.audit import audit
from app.core.errors import Conflict, NotFound, ValidationFailed
from app.models import (
    Campaign,
    MissionTemplate,
    SavingsGoal,
    SavingsMovement,
    SavingsPeriod,
    User,
    UserMission,
    WalletAccount,
)
from app.services.missions import rewards
from app.services.missions import service as missions
from app.services.savings import periods as P
from app.services.wallet import clock

MIN_TARGET, MAX_TARGET = 1_000, 1_000_000  # 1 DT .. 1,000 DT per month: no minimum wealth required
MAX_ACTIVE_GOALS = 3
SUGGESTED_TARGETS = [10_000, 20_000, 50_000, 100_000]


def _hash(payload: dict) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def own_goal(db: Session, user: User, goal_id: int) -> SavingsGoal:
    g = db.get(SavingsGoal, goal_id)
    if g is None or g.user_id != user.id:
        raise NotFound("Savings goal not found")
    return g


def create_goal(db: Session, *, user: User, account: WalletAccount, purpose: str, monthly_target_millimes: int,
                duration_months: int, affordability_confirmed: bool, join_match: bool, now: datetime) -> SavingsGoal:
    if not affordability_confirmed:
        raise ValidationFailed("Please confirm the monthly amount is affordable for you", code="affordability_required")
    if not MIN_TARGET <= monthly_target_millimes <= MAX_TARGET:
        raise ValidationFailed("Monthly amount must be between 1 DT and 1,000 DT")
    if not 1 <= duration_months <= 24:
        raise ValidationFailed("Duration must be between 1 and 24 months")
    active = db.scalars(select(SavingsGoal).where(SavingsGoal.user_id == user.id,
                                                  SavingsGoal.status.in_(("active", "paused")))).all()
    if len(active) >= MAX_ACTIVE_GOALS:
        raise Conflict(f"You can have up to {MAX_ACTIVE_GOALS} active goals")
    g = SavingsGoal(user_id=user.id, account_id=account.id, purpose=purpose.strip()[:120],
                    monthly_target_millimes=monthly_target_millimes, duration_months=duration_months,
                    start_date=clock.local_date(now), status="active", affordability_confirmed=True,
                    balance_millimes=0, created_at=now)
    db.add(g)
    db.flush()
    journey = missions.enroll(db, user=user, template=missions.template_by_code(db, "SAVINGS_JOURNEY"), now=now,
                              period_key=f"goal:{g.id}", automatic=True)
    journey.progress_target = duration_months
    g.journey_user_mission_id = journey.id
    if join_match:
        enable_match(db, user=user, goal=g, now=now)
    audit(db, actor_user_id=user.id, action="savings.goal_created", entity_type="savings_goal", entity_id=g.id,
          meta={"monthly_target_millimes": monthly_target_millimes, "duration_months": duration_months,
                "match": join_match, "simulated": True})
    db.flush()
    return g


def enable_match(db: Session, *, user: User, goal: SavingsGoal, now: datetime) -> SavingsGoal:
    if goal.match_user_mission_id:
        return goal
    if goal.status not in ("active", "paused"):
        raise ValidationFailed("The sponsor match can only be added to an open goal")
    um = missions.enroll(db, user=user, template=missions.template_by_code(db, "MATCHED_SAVINGS"), now=now,
                         period_key=f"goal:{goal.id}", automatic=True)
    tpl = db.get(MissionTemplate, um.template_id)
    um.progress_target = int(tpl.params["cap_millimes"])
    goal.match_user_mission_id = um.id
    # Savings that existed before joining are not "new": start the high-water mark at the current balance.
    goal.matched_high_water_millimes = max(goal.matched_high_water_millimes, goal.balance_millimes)
    db.flush()
    return goal


def _movement(db: Session, goal: SavingsGoal, kind: str, amount: int, key: str | None, now: datetime) -> SavingsMovement:
    m = SavingsMovement(goal_id=goal.id, kind=kind, amount_millimes=amount, idempotency_key=key,
                        payload_hash=_hash({"kind": kind, "amount": amount}) if key else None,
                        balance_after_millimes=goal.balance_millimes, created_at=now,
                        local_date=clock.local_date(now))
    db.add(m)
    return m


def _replay(db: Session, goal: SavingsGoal, kind: str, amount: int, key: str) -> SavingsMovement | None:
    prior = db.scalar(select(SavingsMovement).where(SavingsMovement.goal_id == goal.id,
                                                    SavingsMovement.idempotency_key == key))
    if prior is None:
        return None
    if prior.payload_hash != _hash({"kind": kind, "amount": amount}):
        raise Conflict("Idempotency key already used with a different payload")
    return prior


def deposit(db: Session, *, goal: SavingsGoal, amount: int, key: str, now: datetime) -> tuple[SavingsMovement, bool]:
    if amount <= 0 or amount > 5_000_000:
        raise ValidationFailed("Enter a positive amount (synthetic cap 5,000 DT)")
    prior = _replay(db, goal, "deposit", amount, key)
    if prior:
        return prior, False
    if goal.status == "closed":
        raise ValidationFailed("This goal is closed")
    evaluate_goal(db, goal, now)  # close finished periods before new money lands in the current one
    res = db.execute(update(WalletAccount)
                     .where(WalletAccount.id == goal.account_id, WalletAccount.balance_millimes >= amount)
                     .values(balance_millimes=WalletAccount.balance_millimes - amount)
                     .execution_options(synchronize_session=False))
    if res.rowcount != 1:
        raise ValidationFailed("Not enough spendable balance to move into savings", code="insufficient_funds")
    db.execute(update(SavingsGoal).where(SavingsGoal.id == goal.id)
               .values(balance_millimes=SavingsGoal.balance_millimes + amount)
               .execution_options(synchronize_session=False))
    db.refresh(goal)
    m = _movement(db, goal, "deposit", amount, key, now)
    _flush_or_conflict(db)
    db.expire(db.get(WalletAccount, goal.account_id), ["balance_millimes"])
    return m, True


def withdraw(db: Session, *, goal: SavingsGoal, amount: int, key: str, now: datetime) -> tuple[SavingsMovement, bool]:
    """Always allowed up to the savings balance: no lock, no fee, vested rewards are kept."""
    if amount <= 0:
        raise ValidationFailed("Enter a positive amount")
    prior = _replay(db, goal, "withdrawal", amount, key)
    if prior:
        return prior, False
    evaluate_goal(db, goal, now)
    res = db.execute(update(SavingsGoal)
                     .where(SavingsGoal.id == goal.id, SavingsGoal.balance_millimes >= amount)
                     .values(balance_millimes=SavingsGoal.balance_millimes - amount)
                     .execution_options(synchronize_session=False))
    if res.rowcount != 1:
        raise ValidationFailed("You cannot withdraw more than your savings balance", code="insufficient_savings")
    db.execute(update(WalletAccount).where(WalletAccount.id == goal.account_id)
               .values(balance_millimes=WalletAccount.balance_millimes + amount)
               .execution_options(synchronize_session=False))
    db.refresh(goal)
    m = _movement(db, goal, "withdrawal", amount, key, now)
    _flush_or_conflict(db)
    db.expire(db.get(WalletAccount, goal.account_id), ["balance_millimes"])
    return m, True


def _flush_or_conflict(db: Session) -> None:
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise Conflict("This request was already processed; refresh to see the result") from None


def set_paused(db: Session, *, goal: SavingsGoal, paused: bool, actor_user_id: int, now: datetime) -> SavingsGoal:
    evaluate_goal(db, goal, now)
    if paused and goal.status != "active":
        raise ValidationFailed("Only an active goal can be paused")
    if not paused and goal.status != "paused":
        raise ValidationFailed("Only a paused goal can be resumed")
    goal.status = "paused" if paused else "active"
    _movement(db, goal, "pause" if paused else "resume", 0, None, now)
    audit(db, actor_user_id=actor_user_id, action="savings.paused" if paused else "savings.resumed",
          entity_type="savings_goal", entity_id=goal.id)
    db.flush()
    return goal


def evaluate_goal(db: Session, goal: SavingsGoal, now: datetime) -> list[SavingsPeriod]:
    """Close every period whose boundary has passed (Africa/Tunis date). Idempotent: a closed
    period is never re-opened, milestones and matches use unique reward keys."""
    if goal.status in ("completed", "closed"):
        return []
    today = clock.local_date(now)
    journey_tpl = missions.template_by_code(db, "SAVINGS_JOURNEY")
    match_tpl = missions.template_by_code(db, "MATCHED_SAVINGS")
    campaign = db.get(Campaign, journey_tpl.campaign_id)
    moves = [P.Move(m.local_date, m.kind, m.amount_millimes) for m in db.scalars(
        select(SavingsMovement).where(SavingsMovement.goal_id == goal.id).order_by(SavingsMovement.id)).all()]
    closed: list[SavingsPeriod] = []
    last = db.scalar(select(SavingsPeriod.period_index).where(SavingsPeriod.goal_id == goal.id)
                     .order_by(SavingsPeriod.period_index.desc()).limit(1)) or 0
    idx = last + 1
    milestones = journey_tpl.params["milestones"]
    bonus_cap = int(journey_tpl.params["max_total_millimes"])
    while idx <= goal.duration_months + 24:
        start, end = P.period_bounds(goal.start_date, idx)
        if end > today:
            break
        bonus_paid = sum(int(milestones[str(n)]) for n in (1, 3, 6, 12) if n <= goal.qualifying_months
                         and str(n) in milestones)
        r = P.evaluate_period(moves=moves, start_anchor=goal.start_date, index=idx,
                              monthly_target=goal.monthly_target_millimes, qualifying_so_far=goal.qualifying_months,
                              milestones=milestones, bonus_paid_so_far=bonus_paid, bonus_cap=bonus_cap,
                              match_enabled=goal.match_user_mission_id is not None,
                              match_pct=int(match_tpl.params["match_pct"]),
                              match_cap=int(match_tpl.params["cap_millimes"]),
                              matched_so_far=goal.matched_total_millimes, high_water=goal.matched_high_water_millimes,
                              retention_days=int(match_tpl.params["retention_days"]))
        row = SavingsPeriod(goal_id=goal.id, period_index=idx, start_date=r.start, end_date=r.end,
                            deposits_millimes=r.deposits, withdrawals_millimes=r.withdrawals,
                            net_own_millimes=r.net_own, opening_principal_millimes=r.opening,
                            closing_principal_millimes=r.closing, retained_principal_millimes=r.retained,
                            paused=r.paused, qualified=r.qualified, milestone=r.milestone,
                            match_millimes=r.match, reason=r.reason, closed_at=now)
        db.add(row)
        db.flush()
        journey = db.get(UserMission, goal.journey_user_mission_id)
        if r.qualified:
            goal.qualifying_months += 1
            goal.current_streak += 1
            journey.progress_count = goal.qualifying_months
            journey.status = "in_progress"
        else:
            goal.current_streak = 0
        if r.milestone and r.milestone_bonus > 0:
            rewards.grant_cash(db, user_id=goal.user_id, campaign=campaign, user_mission_id=journey.id,
                               key=f"savings:{goal.id}:m{r.milestone}", amount=r.milestone_bonus,
                               title=f"Savings milestone: {r.milestone} month(s)", hold_hours=0, now=now,
                               reason="Qualifying months reached; own principal retained")
        if r.match > 0:
            match_um = db.get(UserMission, goal.match_user_mission_id)
            e = rewards.grant_cash(db, user_id=goal.user_id, campaign=campaign, user_mission_id=match_um.id,
                                   key=f"match:{goal.id}:p{idx}", amount=r.match,
                                   title=f"Sponsor match on retained savings (month {idx})", hold_hours=0, now=now,
                                   reason="5% of new own savings kept for 7 days, above the matched high-water mark")
            if e.status == "issued":
                goal.matched_total_millimes += r.match
                goal.matched_high_water_millimes = r.new_high_water
                match_um.progress_count = goal.matched_total_millimes
                match_um.status = "in_progress"
        if goal.qualifying_months >= goal.duration_months:
            goal.status = "completed"
            journey.status = "issued"
            audit(db, actor_user_id=goal.user_id, action="savings.journey_completed", entity_type="savings_goal",
                  entity_id=goal.id)
        closed.append(row)
        db.flush()
        if goal.status == "completed":
            break
        idx += 1
    return closed


def evaluate_all(db: Session, now: datetime) -> int:
    n = 0
    for g in db.scalars(select(SavingsGoal).where(SavingsGoal.status.in_(("active", "paused")))).all():
        n += len(evaluate_goal(db, g, now))
    return n


def goal_out(db: Session, goal: SavingsGoal, now: datetime) -> dict:
    periods_ = db.scalars(select(SavingsPeriod).where(SavingsPeriod.goal_id == goal.id)
                          .order_by(SavingsPeriod.period_index)).all()
    moves = db.scalars(select(SavingsMovement).where(SavingsMovement.goal_id == goal.id)
                       .order_by(SavingsMovement.id.desc()).limit(50)).all()
    journey_tpl = missions.template_by_code(db, "SAVINGS_JOURNEY")
    milestones = journey_tpl.params["milestones"]
    current_idx = (periods_[-1].period_index + 1) if periods_ else 1
    cur_start, cur_end = P.period_bounds(goal.start_date, current_idx)
    cur_moves = [m for m in moves if m.kind in ("deposit", "withdrawal") and cur_start <= m.local_date < cur_end]
    net_now = sum(m.amount_millimes if m.kind == "deposit" else -m.amount_millimes for m in cur_moves)
    next_ms = next((int(n) for n in sorted(milestones, key=int) if int(n) > goal.qualifying_months
                    and int(n) <= goal.duration_months), None)
    return {
        "id": goal.id, "purpose": goal.purpose, "status": goal.status,
        "monthly_target_millimes": goal.monthly_target_millimes, "duration_months": goal.duration_months,
        "start_date": goal.start_date.isoformat(), "balance_millimes": goal.balance_millimes,
        "planned_total_millimes": goal.monthly_target_millimes * goal.duration_months,
        "qualifying_months": goal.qualifying_months, "current_streak": goal.current_streak,
        "current_period": {"index": current_idx, "start": cur_start.isoformat(), "ends": cur_end.isoformat(),
                           "net_saved_millimes": net_now,
                           "remaining_to_target_millimes": max(goal.monthly_target_millimes - net_now, 0)},
        "milestones": [{"months": int(n), "bonus_millimes": int(v), "reached": goal.qualifying_months >= int(n)}
                       for n, v in sorted(milestones.items(), key=lambda kv: int(kv[0]))
                       if int(n) <= goal.duration_months],
        "next_milestone_months": next_ms,
        "sponsor_match": {"enabled": goal.match_user_mission_id is not None,
                          "matched_total_millimes": goal.matched_total_millimes,
                          "high_water_millimes": goal.matched_high_water_millimes, "cap_millimes": 60000},
        "periods": [{"index": p.period_index, "start": p.start_date.isoformat(), "end": p.end_date.isoformat(),
                     "net_own_millimes": p.net_own_millimes, "closing_principal_millimes": p.closing_principal_millimes,
                     "paused": p.paused, "qualified": p.qualified, "milestone": p.milestone,
                     "match_millimes": p.match_millimes, "explanation": p.reason} for p in periods_],
        "movements": [{"kind": m.kind, "amount_millimes": m.amount_millimes, "date": m.local_date.isoformat(),
                       "balance_after_millimes": m.balance_after_millimes} for m in moves],
        "policy": ("Withdraw any time with no fee; rewards already paid are kept. A month counts when your own "
                   "net saving reaches your monthly amount and your savings reach the total planned so far. "
                   "No interest. Simulated money."),
        "simulated": True,
    }
