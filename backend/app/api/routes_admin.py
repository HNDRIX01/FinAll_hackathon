"""Role-gated operations portals.

* Sponsor campaign managers (`sponsor` role): their own sponsor's campaigns and AGGREGATE metrics
  only. No applicant-level financial data, no assessments, no wallets.
* Demo operator (`demo_admin` role, demo mode only): monotonic demo clock and predeclared
  scenario actions (incoming customer payment, shop refund, demo top-up). There is no
  impersonation endpoint and ordinary users cannot mint funds."""

from __future__ import annotations

from datetime import timedelta

from fastapi import APIRouter, Depends, Header, Response
from pydantic import Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.base import InModel
from app.core.audit import audit
from app.core.config import get_settings
from app.core.database import get_db
from app.core.deps import Actor, require_demo_admin, require_sponsor
from app.core.errors import Conflict, Forbidden, NotFound, ValidationFailed
from app.models import (
    Campaign,
    MissionEvent,
    MissionTemplate,
    RewardLedger,
    User,
    UserMission,
    WalletAccount,
    WalletTransfer,
)
from app.services import dispatcher
from app.services.missions import rewards
from app.services.savings import service as savings
from app.services.wallet import clock, transfers

router = APIRouter()


# ------------------------------------------------------------------ sponsor campaigns
def _own_campaign(db: Session, actor: Actor, campaign_id: int) -> Campaign:
    c = db.get(Campaign, campaign_id)
    if c is None or c.sponsor_id != actor.user.sponsor_id:
        raise NotFound("Campaign not found")
    return c


def _pool_headroom(db: Session, sponsor_id: int, exclude_id: int | None = None) -> int:
    """Pool money not yet committed: pool balance - sum(budget - issued) of the sponsor's other open campaigns."""
    camps = db.scalars(select(Campaign).where(Campaign.sponsor_id == sponsor_id, Campaign.status != "ended")).all()
    pool_id = next((c.pool_account_id for c in camps if c.pool_account_id), None)
    pool = db.get(WalletAccount, pool_id) if pool_id else db.scalar(
        select(WalletAccount).where(WalletAccount.kind == "sponsor_pool", WalletAccount.sponsor_id == sponsor_id))
    if pool is None:
        return 0
    committed = sum(c.budget_cash_millimes - c.issued_cash_millimes for c in camps if c.id != exclude_id)
    return pool.balance_millimes - committed


def campaign_out(db: Session, c: Campaign) -> dict:
    return {"id": c.id, "code": c.code, "name": c.name, "description": c.description, "status": c.status,
            "starts_at": c.starts_at.isoformat(), "ends_at": c.ends_at.isoformat(),
            "budget_cash_millimes": c.budget_cash_millimes, "reserved_cash_millimes": c.reserved_cash_millimes,
            "issued_cash_millimes": c.issued_cash_millimes, "released_cash_millimes": c.released_cash_millimes,
            "remaining_cash_millimes": rewards.remaining_cash(c), "points_budget": c.points_budget,
            "points_issued": c.points_issued, "points_reversed": c.points_reversed,
            "stacking_allowed": c.stacking_allowed, "target_audience": c.target_audience,
            "live": rewards.campaign_live(c, clock.now(db)), "simulated": True}


@router.get("/admin/campaigns")
def list_campaigns(actor: Actor = Depends(require_sponsor), db: Session = Depends(get_db)) -> dict:
    camps = db.scalars(select(Campaign).where(Campaign.sponsor_id == actor.user.sponsor_id)
                       .order_by(Campaign.id)).all()
    return {"campaigns": [campaign_out(db, c) for c in camps],
            "unallocated_pool_millimes": _pool_headroom(db, actor.user.sponsor_id),
            "note": "SIMULATED sponsor funds. Aggregate metrics only; no access to individual assessments."}


class CampaignIn(InModel):
    code: str = Field(pattern=r"^[A-Z0-9][A-Z0-9-]{2,39}$")
    name: str = Field(min_length=3, max_length=120)
    description: str = Field("", max_length=500)
    budget_cash_millimes: int = Field(ge=0, le=100_000_000)
    points_budget: int = Field(0, ge=0, le=10_000_000)
    duration_days: int = Field(90, ge=1, le=730)
    target_audience: str = Field("All demo users", max_length=120)


@router.post("/admin/campaigns", status_code=201)
def create_campaign(body: CampaignIn, actor: Actor = Depends(require_sponsor), db: Session = Depends(get_db)) -> dict:
    if db.scalar(select(Campaign).where(Campaign.code == body.code)):
        raise Conflict("Campaign code already exists")
    if body.budget_cash_millimes > _pool_headroom(db, actor.user.sponsor_id):
        raise ValidationFailed("Budget exceeds the sponsor pool's uncommitted demo funds", code="budget_exceeds_pool")
    pool = db.scalar(select(WalletAccount).where(WalletAccount.kind == "sponsor_pool",
                                                 WalletAccount.sponsor_id == actor.user.sponsor_id))
    now = clock.now(db)
    c = Campaign(sponsor_id=actor.user.sponsor_id, code=body.code, name=body.name, description=body.description,
                 status="draft", starts_at=now, ends_at=now + timedelta(days=body.duration_days),
                 budget_cash_millimes=body.budget_cash_millimes, points_budget=body.points_budget,
                 target_audience=body.target_audience, pool_account_id=pool.id if pool else None,
                 created_by_user_id=actor.id)
    db.add(c)
    db.flush()
    audit(db, actor_user_id=actor.id, action="campaign.created", entity_type="campaign", entity_id=c.id,
          meta={"budget_cash_millimes": c.budget_cash_millimes})
    db.commit()
    return campaign_out(db, c)


class CampaignPatch(InModel):
    status: str | None = Field(None, pattern="^(active|paused|ended)$")
    budget_cash_millimes: int | None = Field(None, ge=0, le=100_000_000)
    points_budget: int | None = Field(None, ge=0, le=10_000_000)
    name: str | None = Field(None, min_length=3, max_length=120)
    description: str | None = Field(None, max_length=500)
    extend_days: int | None = Field(None, ge=1, le=365)


TRANSITIONS = {"draft": {"active", "ended"}, "active": {"paused", "ended"}, "paused": {"active", "ended"},
               "ended": set()}


@router.patch("/admin/campaigns/{campaign_id}")
def update_campaign(campaign_id: int, body: CampaignPatch, actor: Actor = Depends(require_sponsor),
                    db: Session = Depends(get_db)) -> dict:
    c = _own_campaign(db, actor, campaign_id)
    if body.status and body.status != c.status:
        if body.status not in TRANSITIONS[c.status]:
            raise ValidationFailed(f"Cannot move a {c.status} campaign to {body.status}")
        c.status = body.status
    if body.budget_cash_millimes is not None:
        if body.budget_cash_millimes < c.reserved_cash_millimes + c.issued_cash_millimes:
            raise ValidationFailed("Budget cannot go below cash already reserved or paid")
        if body.budget_cash_millimes - c.issued_cash_millimes > _pool_headroom(db, c.sponsor_id, exclude_id=c.id):
            raise ValidationFailed("Budget exceeds the sponsor pool's uncommitted demo funds",
                                   code="budget_exceeds_pool")
        c.budget_cash_millimes = body.budget_cash_millimes
    if body.points_budget is not None:
        if body.points_budget < c.points_issued:
            raise ValidationFailed("Points budget cannot go below points already issued")
        c.points_budget = body.points_budget
    if body.name:
        c.name = body.name
    if body.description is not None:
        c.description = body.description
    if body.extend_days:
        c.ends_at = c.ends_at + timedelta(days=body.extend_days)
    audit(db, actor_user_id=actor.id, action="campaign.updated", entity_type="campaign", entity_id=c.id,
          meta=body.model_dump(exclude_none=True))
    db.commit()
    return campaign_out(db, c)


@router.get("/admin/campaigns/{campaign_id}/metrics")
def campaign_metrics(campaign_id: int, actor: Actor = Depends(require_sponsor), db: Session = Depends(get_db)) -> dict:
    """Aggregates only: counts and sums, never user identities or financial assessments."""
    c = _own_campaign(db, actor, campaign_id)
    per_template = []
    for t in db.scalars(select(MissionTemplate).where(MissionTemplate.campaign_id == c.id)).all():
        ums = db.scalars(select(UserMission).where(UserMission.template_id == t.id)).all()
        ids = [u.id for u in ums]
        eligible = db.scalar(select(func.count(MissionEvent.id)).where(MissionEvent.user_mission_id.in_(ids),
                                                                       MissionEvent.eligible.is_(True),
                                                                       MissionEvent.reversed.is_(False))) if ids else 0
        per_template.append({
            "code": t.code, "title": t.title,
            "enrolled_users": len({u.user_id for u in ums}),
            "completed": sum(1 for u in ums if u.status in ("issued", "reward_pending", "completed")),
            "in_progress": sum(1 for u in ums if u.status == "in_progress"),
            "reversed": sum(1 for u in ums if u.status == "reversed"),
            "eligible_digital_events": eligible or 0})
    entries = db.scalars(select(RewardLedger).where(RewardLedger.campaign_id == c.id)).all()
    return {"campaign": campaign_out(db, c), "missions": per_template,
            "rewards": {"cash_entries_issued": sum(1 for e in entries if e.kind == "cash" and e.status == "issued"),
                        "cash_entries_pending": sum(1 for e in entries if e.kind == "cash" and e.status == "pending"),
                        "unfunded_entries": sum(1 for e in entries if e.status == "unfunded"),
                        "reversed_entries": sum(1 for e in entries if e.status in ("reversed", "reversal_due"))},
            "budget_utilization_pct": round(100 * (c.issued_cash_millimes + c.reserved_cash_millimes)
                                            / c.budget_cash_millimes, 1) if c.budget_cash_millimes else None,
            "note": "Aggregate, synthetic demo metrics. No individual user data is available to sponsors."}


# ------------------------------------------------------------------ demo operator
def _demo_only() -> None:
    if not get_settings().demo_mode:
        raise Forbidden("Demo operations are disabled outside synthetic demo mode")


def _user_account(db: Session, user_id: int) -> WalletAccount:
    u = db.get(User, user_id)
    if u is None or u.role != "merchant":
        raise NotFound("Demo user not found")
    return transfers.ensure_user_account(db, u)


def _directory(db: Session, public_id: str) -> WalletAccount:
    acc = db.scalar(select(WalletAccount).where(WalletAccount.public_id == public_id))
    if acc is None:
        raise NotFound("Demo directory account not found; run the Phase 2 seed")
    return acc


@router.get("/admin/demo/state")
def demo_state(actor: Actor = Depends(require_demo_admin), db: Session = Depends(get_db)) -> dict:
    _demo_only()
    users = db.scalars(select(User).where(User.role == "merchant").order_by(User.id)).all()
    return {"clock": clock.state(db),
            "users": [{"user_id": u.id, "display_name": u.display_name, "email": u.email} for u in users],
            "scenarios": ["customer-payment", "refund", "top-up"],
            "label": "SIMULATED demo controls; never available to ordinary users"}


class ClockIn(InModel):
    days: int = Field(0, ge=0, le=366)
    months: int = Field(0, ge=0, le=13)


@router.post("/admin/demo/advance-clock")
def advance_clock(body: ClockIn, actor: Actor = Depends(require_demo_admin), db: Session = Depends(get_db)) -> dict:
    _demo_only()
    st = clock.advance(db, actor_user_id=actor.id, days=body.days, months=body.months)
    now = clock.now(db)
    closed = savings.evaluate_all(db, now)
    released = rewards.release_due(db, now)
    db.commit()
    return {"clock": st, "savings_periods_closed": closed, "held_rewards_released": released}


class CustomerPaymentIn(InModel):
    user_id: int
    amount_millimes: int = Field(gt=0, le=transfers.MAX_TRANSFER_MILLIMES)
    reference: str | None = Field(None, max_length=60)
    from_account: str = Field("INC-DEMO-CUSTOMER", pattern="^INC-DEMO-(CUSTOMER|FRIEND)$")


class LearningSeedIn(InModel):
    email: str = Field(min_length=3, max_length=200)
    days: int = Field(29, ge=1, le=29)


@router.post("/admin/demo/learning-progress")
def demo_learning_progress(body: LearningSeedIn, actor: Actor = Depends(require_demo_admin),
                           db: Session = Depends(get_db)) -> dict:
    """Demo shortcut (D46): fill a user's earlier learning days up to 29, labelled demo-seeded. The 30th day,
    and with it the one-time 5 DT reward, can only be earned by answering in the app."""
    from app.models import User
    from app.services.learn import challenge

    user = db.scalar(select(User).where(User.email == body.email.strip().lower()))
    if user is None:
        raise NotFound("No user with that email")
    out = challenge.demo_seed_progress(db, actor_user_id=actor.id, user=user, days=body.days, now=clock.now(db))
    db.commit()
    return {"user": user.display_name, "completed_days": out["completed_days"], "seeded": out["seeded"],
            "label": "SIMULATED demo progress: earlier days filled by the demo operator"}


@router.post("/admin/demo/scenario/customer-payment", status_code=201)
def scenario_customer_payment(body: CustomerPaymentIn, response: Response,
                              idempotency_key: str = Header(..., alias="Idempotency-Key"),
                              actor: Actor = Depends(require_demo_admin), db: Session = Depends(get_db)) -> dict:
    """A predeclared demo person pays a user (incoming money); classification stays server-side."""
    _demo_only()
    now = clock.now(db)
    acc = _user_account(db, body.user_id)
    sender = _directory(db, body.from_account)
    t, created = transfers.create_transfer(db, sender=sender, recipient_id=acc.id, amount_millimes=body.amount_millimes,
                                           kind="payment", idempotency_key=idempotency_key, now=now,
                                           reference=body.reference, note="Demo scenario: incoming payment",
                                           initiated_by_user_id=actor.id)
    if created:
        dispatcher.dispatch_transfer(db, t, now)
        audit(db, actor_user_id=actor.id, action="demo.scenario_customer_payment", entity_type="wallet_transfer",
              entity_id=t.id, meta={"user_id": body.user_id, "amount_millimes": body.amount_millimes})
    else:
        response.status_code = 200
    db.commit()
    return {"receipt": transfers.transfer_out(db, t, acc.id), "replayed": not created}


class RefundScenarioIn(InModel):
    transfer_id: int
    amount_millimes: int = Field(gt=0, le=transfers.MAX_TRANSFER_MILLIMES)


@router.post("/admin/demo/scenario/refund", status_code=201)
def scenario_refund(body: RefundScenarioIn, response: Response,
                    idempotency_key: str = Header(..., alias="Idempotency-Key"),
                    actor: Actor = Depends(require_demo_admin), db: Session = Depends(get_db)) -> dict:
    """A demo shop (directory account) refunds a user's payment."""
    _demo_only()
    now = clock.now(db)
    original = db.get(WalletTransfer, body.transfer_id)
    if original is None:
        raise NotFound("Transfer not found")
    shop = db.get(WalletAccount, original.recipient_account_id)
    if shop.kind != "directory":
        raise ValidationFailed("Scenario refunds are for payments to demo directory shops; users refund their own "
                               "sales from their wallet")
    rev, created = transfers.reverse(db, original=original, amount_millimes=body.amount_millimes,
                                     idempotency_key=idempotency_key, now=now, initiated_by_user_id=actor.id,
                                     note="Demo scenario: shop refund")
    if created:
        dispatcher.dispatch_reversal(db, original, rev, now)
        audit(db, actor_user_id=actor.id, action="demo.scenario_refund", entity_type="wallet_transfer",
              entity_id=rev.id, meta={"original": original.id, "amount_millimes": body.amount_millimes})
    else:
        response.status_code = 200
    db.commit()
    return {"receipt": transfers.transfer_out(db, rev, original.sender_account_id), "replayed": not created}


class TopUpIn(InModel):
    user_id: int
    amount_millimes: int = Field(gt=0, le=transfers.MAX_TRANSFER_MILLIMES)


@router.post("/admin/demo/scenario/top-up", status_code=201)
def scenario_top_up(body: TopUpIn, response: Response, idempotency_key: str = Header(..., alias="Idempotency-Key"),
                    actor: Actor = Depends(require_demo_admin), db: Session = Depends(get_db)) -> dict:
    """Demo funding (not income, not canonical history, never mission-eligible)."""
    _demo_only()
    now = clock.now(db)
    acc = _user_account(db, body.user_id)
    system = _directory(db, "INC-SYSTEM-FUNDING")
    t, created = transfers.create_transfer(db, sender=system, recipient_id=acc.id, amount_millimes=body.amount_millimes,
                                           kind="demo_topup", idempotency_key=idempotency_key, now=now,
                                           note="Demo top-up (synthetic funds, not income)",
                                           initiated_by_user_id=actor.id)
    if created:
        dispatcher.dispatch_transfer(db, t, now)
        audit(db, actor_user_id=actor.id, action="demo.scenario_top_up", entity_type="wallet_transfer",
              entity_id=t.id, meta={"user_id": body.user_id, "amount_millimes": body.amount_millimes})
    else:
        response.status_code = 200
    db.commit()
    return {"receipt": transfers.transfer_out(db, t, acc.id), "replayed": not created}
