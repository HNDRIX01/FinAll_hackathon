"""Inclusion Save (SIMULATED compte épargne): goals, deposits, always-allowed withdrawals,
pause/resume and on-demand period evaluation."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Header, Response
from pydantic import Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.base import InModel
from app.core.database import get_db
from app.core.deps import Actor, require_merchant
from app.models import SavingsGoal
from app.services.savings import service as savings
from app.services.wallet import clock, transfers

router = APIRouter()


@router.get("/savings/goals")
def list_goals(actor: Actor = Depends(require_merchant), db: Session = Depends(get_db)) -> dict:
    now = clock.now(db)
    acc = transfers.ensure_user_account(db, actor.user)
    goals = db.scalars(select(SavingsGoal).where(SavingsGoal.user_id == actor.id)
                       .order_by(SavingsGoal.id.desc())).all()
    for g in goals:
        savings.evaluate_goal(db, g, now)
    out = {"goals": [savings.goal_out(db, g, now) for g in goals], "spendable_millimes": acc.balance_millimes,
           "suggested_monthly_millimes": savings.SUGGESTED_TARGETS, "demo_date": clock.local_date(now).isoformat()}
    db.commit()
    return out


class GoalIn(InModel):
    purpose: str = Field("", max_length=120)
    monthly_target_millimes: int = Field(ge=savings.MIN_TARGET, le=savings.MAX_TARGET)
    duration_months: int = Field(12, ge=1, le=24)
    affordability_confirmed: bool
    join_match: bool = False


@router.post("/savings/goals", status_code=201)
def create_goal(body: GoalIn, actor: Actor = Depends(require_merchant), db: Session = Depends(get_db)) -> dict:
    now = clock.now(db)
    acc = transfers.ensure_user_account(db, actor.user)
    g = savings.create_goal(db, user=actor.user, account=acc, purpose=body.purpose or "My savings",
                            monthly_target_millimes=body.monthly_target_millimes,
                            duration_months=body.duration_months,
                            affordability_confirmed=body.affordability_confirmed, join_match=body.join_match, now=now)
    db.commit()
    return savings.goal_out(db, g, now)


@router.get("/savings/goals/{goal_id}")
def get_goal(goal_id: int, actor: Actor = Depends(require_merchant), db: Session = Depends(get_db)) -> dict:
    now = clock.now(db)
    g = savings.own_goal(db, actor.user, goal_id)
    savings.evaluate_goal(db, g, now)
    db.commit()
    return savings.goal_out(db, g, now)


class AmountIn(InModel):
    amount_millimes: int = Field(gt=0, le=5_000_000)


def _move(kind: str, goal_id: int, body: AmountIn, response: Response, key: str, actor: Actor,
          db: Session) -> dict:
    now = clock.now(db)
    g = savings.own_goal(db, actor.user, goal_id)
    fn = savings.deposit if kind == "deposit" else savings.withdraw
    m, created = fn(db, goal=g, amount=body.amount_millimes, key=key, now=now)
    if not created:
        response.status_code = 200
    db.commit()
    acc = transfers.ensure_user_account(db, actor.user)
    return {"movement": {"kind": m.kind, "amount_millimes": m.amount_millimes, "date": m.local_date.isoformat(),
                         "balance_after_millimes": m.balance_after_millimes},
            "replayed": not created, "goal": savings.goal_out(db, g, now), "spendable_millimes": acc.balance_millimes,
            "note": "Moved between your own spendable and savings balances. Not income, not spending."}


@router.post("/savings/goals/{goal_id}/deposit", status_code=201)
def deposit(goal_id: int, body: AmountIn, response: Response, idempotency_key: str = Header(..., alias="Idempotency-Key"),
            actor: Actor = Depends(require_merchant), db: Session = Depends(get_db)) -> dict:
    return _move("deposit", goal_id, body, response, idempotency_key, actor, db)


@router.post("/savings/goals/{goal_id}/withdraw", status_code=201)
def withdraw(goal_id: int, body: AmountIn, response: Response,
             idempotency_key: str = Header(..., alias="Idempotency-Key"),
             actor: Actor = Depends(require_merchant), db: Session = Depends(get_db)) -> dict:
    return _move("withdrawal", goal_id, body, response, idempotency_key, actor, db)


@router.post("/savings/goals/{goal_id}/pause")
def pause(goal_id: int, actor: Actor = Depends(require_merchant), db: Session = Depends(get_db)) -> dict:
    now = clock.now(db)
    g = savings.set_paused(db, goal=savings.own_goal(db, actor.user, goal_id), paused=True, actor_user_id=actor.id,
                           now=now)
    db.commit()
    return savings.goal_out(db, g, now)


@router.post("/savings/goals/{goal_id}/resume")
def resume(goal_id: int, actor: Actor = Depends(require_merchant), db: Session = Depends(get_db)) -> dict:
    now = clock.now(db)
    g = savings.set_paused(db, goal=savings.own_goal(db, actor.user, goal_id), paused=False, actor_user_id=actor.id,
                           now=now)
    db.commit()
    return savings.goal_out(db, g, now)


@router.post("/savings/goals/{goal_id}/match")
def join_match(goal_id: int, actor: Actor = Depends(require_merchant), db: Session = Depends(get_db)) -> dict:
    now = clock.now(db)
    g = savings.enable_match(db, user=actor.user, goal=savings.own_goal(db, actor.user, goal_id), now=now)
    db.commit()
    return savings.goal_out(db, g, now)
