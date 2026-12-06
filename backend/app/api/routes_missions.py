"""Missions, rewards, recommendations and lessons for the ordinary user. Progress comes only
from settled server events; XP/points are visibly separate from the financial assessment."""

from __future__ import annotations

from collections import defaultdict

from fastapi import APIRouter, Depends, Query
from pydantic import Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.base import InModel
from app.core.database import get_db
from app.core.deps import Actor, require_merchant
from app.core.time import today
from app.models import (
    Campaign,
    ImportBatch,
    LessonCompletion,
    MissionTemplate,
    RewardLedger,
    UserMission,
)
from app.services.missions import catalog, learning, recommendations, rewards
from app.services.missions import service as missions
from app.services.wallet import clock, transfers

router = APIRouter()

FLOW_HREF = {"savings_journey": "/merchant/save", "matched_savings": "/merchant/save",
             "lesson_completion": "/merchant/learn", "daily_learning": "/merchant/learn",
             "first_merchant_purchase": "/merchant/pay",
             "distinct_day_purchases": "/merchant/pay", "everyday_purchases": "/merchant/pay",
             "first_customer_receipt": "/merchant/pay"}


@router.get("/missions")
def list_missions(actor: Actor = Depends(require_merchant), db: Session = Depends(get_db)) -> dict:
    now = clock.now(db)
    acc = transfers.ensure_user_account(db, actor.user)
    missions.ensure_auto_enrollments(db, actor.user, acc, now)
    missions.mark_status_refresh(db, actor.user, now)
    by_tpl: dict[int, list[UserMission]] = defaultdict(list)
    for um in db.scalars(select(UserMission).where(UserMission.user_id == actor.id)
                         .order_by(UserMission.id.desc())).all():
        by_tpl[um.template_id].append(um)
    items = []
    for t in db.scalars(select(MissionTemplate).where(MissionTemplate.status == "active")
                        .order_by(MissionTemplate.id)).all():
        campaign = db.get(Campaign, t.campaign_id) if t.campaign_id else None
        ums = by_tpl.get(t.id, [])
        current = ums[0] if ums else None
        active = [missions.enrollment_out(um, t) for um in ums if um.status in missions.ACTIVE]
        items.append({**missions.template_out(t, campaign, now),
                      "state": current.status if current else "available",
                      "current": missions.enrollment_out(current, t) if current else None,
                      "active_enrollments": active,
                      "completed_count": sum(1 for um in ums if um.status in ("issued", "reward_pending")),
                      "href": FLOW_HREF.get(t.rule, "/merchant/missions")})
    points = rewards.points_balance(db, actor.id)
    db.commit()
    return {"missions": items, "future_missions": catalog.FUTURE_MISSIONS, "points": points,
            **catalog.level_for(points),
            "note": "Missions and points never change your financial assessment. Simulated rewards."}


@router.post("/missions/{code}/enroll", status_code=201)
def enroll(code: str, actor: Actor = Depends(require_merchant), db: Session = Depends(get_db)) -> dict:
    now = clock.now(db)
    transfers.ensure_user_account(db, actor.user)
    t = missions.template_by_code(db, code)
    um = missions.enroll(db, user=actor.user, template=t, now=now)
    db.commit()
    return missions.enrollment_out(um, t)


@router.get("/missions/recommendations")
def mission_recommendations(actor: Actor = Depends(require_merchant), db: Session = Depends(get_db)) -> dict:
    return recommendations.recommend(db, actor.user, today())


@router.get("/rewards/summary")
def rewards_summary(actor: Actor = Depends(require_merchant), db: Session = Depends(get_db)) -> dict:
    now = clock.now(db)
    transfers.ensure_user_account(db, actor.user)
    rewards.release_due(db, now, user_id=actor.id)
    entries = db.scalars(select(RewardLedger).where(RewardLedger.user_id == actor.id)).all()
    points = rewards.points_balance(db, actor.id)

    def cash(status: str) -> int:
        return sum(e.cash_millimes for e in entries if e.kind == "cash" and e.status == status)

    codes_done = set(db.scalars(select(MissionTemplate.code).join(UserMission, UserMission.template_id ==
                                                                  MissionTemplate.id)
                                .where(UserMission.user_id == actor.id,
                                       UserMission.status.in_(("issued", "reward_pending")))).all())
    lessons = db.scalar(select(func.count(LessonCompletion.id)).where(LessonCompletion.user_id == actor.id)) or 0
    confirmed = db.scalar(select(func.count(ImportBatch.id)).where(ImportBatch.merchant_id == actor.merchant_id,
                                                                   ImportBatch.status == "confirmed")) or 0
    milestone = any(e.issue_key.startswith("savings:") and e.status == "issued" for e in entries)
    acc = transfers.ensure_user_account(db, actor.user)
    from app.services.learn import challenge

    enrollment = challenge.enrollment_for(db, actor.id)
    learned = enrollment.completed_days if enrollment else 0
    db.commit()
    return {
        "points": points, **catalog.level_for(points),
        "cash_issued_millimes": cash("issued"), "cash_pending_millimes": cash("pending"),
        "unfunded_count": sum(1 for e in entries if e.status == "unfunded"),
        "reward_reversal_due_millimes": acc.reward_reversal_due_millimes,
        "badges": [
            {"code": "first_payment", "title": "First digital payment", "earned": "FIRST_PAYMENT" in codes_done},
            {"code": "saving_milestone", "title": "Saving milestone", "earned": milestone},
            {"code": "recordkeeper", "title": "Recordkeeper", "earned": confirmed > 0},
            {"code": "learner", "title": "Learner", "earned": lessons > 0 or learned > 0},
            *({"code": f"learn_{d}", "title": f"{d} days of learning", "earned": learned >= d}
              for d in (*challenge.MILESTONES, challenge.TOTAL_DAYS)),
        ],
        "note": "Points have no cash value in this demo and never change your financial assessment.",
    }


@router.get("/rewards/history")
def rewards_history(limit: int = Query(100, ge=1, le=500), actor: Actor = Depends(require_merchant),
                    db: Session = Depends(get_db)) -> list[dict]:
    rows = db.scalars(select(RewardLedger).where(RewardLedger.user_id == actor.id)
                      .order_by(RewardLedger.id.desc()).limit(limit)).all()
    return [rewards.entry_out(e) for e in rows]


@router.get("/learn/lessons")
def lessons(actor: Actor = Depends(require_merchant), db: Session = Depends(get_db)) -> list[dict]:
    return learning.lessons_out(db, actor.user)


class QuizIn(InModel):
    answers: list[int] = Field(min_length=1, max_length=10)


@router.post("/learn/lessons/{code}/complete")
def complete_lesson(code: str, body: QuizIn, actor: Actor = Depends(require_merchant),
                    db: Session = Depends(get_db)) -> dict:
    transfers.ensure_user_account(db, actor.user)
    out = learning.complete(db, user=actor.user, code=code, answers=body.answers, now=clock.now(db))
    db.commit()
    return out
