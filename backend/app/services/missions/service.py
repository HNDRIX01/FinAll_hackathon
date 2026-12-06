"""Mission orchestration: enrollment, settled-event processing, reversals, expiry, read models.

Progress changes only from settled server events (never from button clicks, imports without
checks or user-chosen categories). Every candidate event is stored once per enrollment
(unique user_mission_id + transfer_id) with its eligibility reason, and progress is always
recomputed from those rows, so refreshes, retries and parallel calls cannot double count."""

from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.audit import audit
from app.core.errors import Conflict, NotFound, ValidationFailed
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
from app.services.missions import rewards, rules

ACTIVE = ("enrolled", "in_progress")
DONE = ("completed", "reward_pending", "issued")


def template_by_code(db: Session, code: str) -> MissionTemplate:
    t = db.scalar(select(MissionTemplate).where(MissionTemplate.code == code, MissionTemplate.status == "active")
                  .order_by(MissionTemplate.version.desc()))
    if t is None:
        raise NotFound("Mission not found")
    return t


def _window_end(t: MissionTemplate, start: datetime) -> datetime | None:
    days = t.params.get("window_days")
    return start + timedelta(days=int(days)) if days else None


def enroll(db: Session, *, user: User, template: MissionTemplate, now: datetime, period_key: str | None = None,
           automatic: bool = False) -> UserMission:
    """Create an enrollment. Windowed missions: once per window (no overlapping enrollment)."""
    if not automatic and not template.joinable:
        raise ValidationFailed("This mission starts automatically or from its own flow; it cannot be joined here")
    expire_due(db, user.id, now)
    if template.period == "lifetime":
        period_key = "lifetime"
    elif template.period == "window":
        current = db.scalar(select(UserMission).where(
            UserMission.user_id == user.id, UserMission.template_id == template.id,
            UserMission.window_ends_at > now, UserMission.status != "expired"))
        if current:
            raise Conflict("You already have this mission for the current period", code="already_enrolled")
        period_key = now.isoformat(timespec="seconds")
    elif period_key is None:
        raise ValidationFailed("period_key required")
    existing = db.scalar(select(UserMission).where(UserMission.user_id == user.id,
                                                   UserMission.template_id == template.id,
                                                   UserMission.period_key == period_key))
    if existing:
        if automatic:
            return existing
        raise Conflict("Already enrolled in this mission", code="already_enrolled")
    um = UserMission(user_id=user.id, template_id=template.id, campaign_id=template.campaign_id,
                     period_key=period_key, status="enrolled", progress_count=0,
                     progress_target=_initial_target(template), enrolled_at=now,
                     window_ends_at=_window_end(template, now), meta={})
    db.add(um)
    db.flush()
    audit(db, actor_user_id=user.id, action="mission.enrolled", entity_type="user_mission", entity_id=um.id,
          meta={"code": template.code, "automatic": automatic})
    return um


def _initial_target(t: MissionTemplate) -> int:
    p = t.params
    return int(p.get("target_days") or p.get("target_count") or (12 if t.rule == "savings_journey" else 1))


def ensure_auto_enrollments(db: Session, user: User, account: WalletAccount, now: datetime) -> None:
    for t in db.scalars(select(MissionTemplate).where(MissionTemplate.auto_enroll.is_(True),
                                                      MissionTemplate.status == "active")).all():
        if t.rule == "first_customer_receipt" and not account.merchant_id:
            continue
        enroll(db, user=user, template=t, now=now, automatic=True)


def expire_due(db: Session, user_id: int, now: datetime) -> None:
    for um in db.scalars(select(UserMission).where(UserMission.user_id == user_id, UserMission.status.in_(ACTIVE),
                                                   UserMission.window_ends_at.is_not(None),
                                                   UserMission.window_ends_at <= now)).all():
        um.status = "expired"
        audit(db, actor_user_id=None, action="mission.expired", entity_type="user_mission", entity_id=um.id)


# ------------------------------------------------------------------ event processing
def process_settled_payment(db: Session, t: WalletTransfer, now: datetime) -> list[dict]:
    """Evaluate a settled transfer for the payer and the recipient. Returns progress summaries."""
    out: list[dict] = []
    sender = db.get(WalletAccount, t.sender_account_id)
    recipient = db.get(WalletAccount, t.recipient_account_id)
    for perspective, acc, other in (("sender", sender, recipient), ("recipient", recipient, sender)):
        if acc.kind != "user" or acc.owner_user_id is None:
            continue
        user = db.get(User, acc.owner_user_id)
        ensure_auto_enrollments(db, user, acc, now)
        expire_due(db, user.id, now)
        enrollments = db.execute(
            select(UserMission, MissionTemplate).join(MissionTemplate, MissionTemplate.id == UserMission.template_id)
            .where(UserMission.user_id == user.id, UserMission.status.in_(ACTIVE),
                   MissionTemplate.rule.in_(rules.EVENT_RULES))
            .with_for_update()).all()
        for um, tpl in enrollments:
            if um.enrolled_at > t.created_at or (um.window_ends_at and t.created_at >= um.window_ends_at):
                continue
            ok, reason = rules.eligibility(tpl.rule, tpl.params, perspective=perspective, kind=t.kind,
                                           classification=t.classification, counterparty_category=other.category,
                                           counterparty_kind=other.kind, amount=t.amount_millimes)
            if not ok and reason in ("not_the_payer", "not_the_recipient"):
                continue  # irrelevant perspective: store nothing
            exists = db.scalar(select(MissionEvent).where(MissionEvent.user_mission_id == um.id,
                                                          MissionEvent.transfer_id == t.id))
            if exists is None:
                db.add(MissionEvent(user_mission_id=um.id, transfer_id=t.id, eligible=ok, reason=reason,
                                    day_key=t.local_date, counterparty_account_id=other.id,
                                    amount_millimes=t.amount_millimes))
                db.flush()
            before = um.progress_count
            recompute(db, um, tpl, now)
            if perspective == "sender" or ok:
                out.append({"code": tpl.code, "title": tpl.title, "counted": ok and um.progress_count > before,
                            "reason": _reason_text(ok, reason, um.progress_count > before),
                            "progress": um.progress_count, "target": um.progress_target, "status": um.status,
                            "owner": perspective})
    return out


def _reason_text(ok: bool, reason: str, advanced: bool) -> str:
    if ok and advanced:
        return "Counted"
    if ok:
        return "Already counted for this day or shop (split purchases count once)"
    return {"recipient_category_not_eligible": "This kind of recipient does not count for this mission",
            "below_minimum_amount": "Below the mission's minimum amount",
            "not_an_eligible_payment": "Not an eligible payment",
            "not_a_customer_sale": "Not a registered customer sale"}.get(reason, reason)


def recompute(db: Session, um: UserMission, tpl: MissionTemplate, now: datetime) -> None:
    events = db.scalars(select(MissionEvent).where(MissionEvent.user_mission_id == um.id)).all()
    cands = [rules.Candidate(e.transfer_id, e.day_key, e.counterparty_account_id, e.amount_millimes, e.eligible,
                             e.reversed) for e in events]
    p = rules.progress(tpl.rule, tpl.params, cands)
    um.progress_count, um.progress_target = p["count"], p["target"]
    um.meta = {**(um.meta or {}), "distinct_days": p.get("distinct_days"),
               "counted_transfer_ids": p["counted_transfer_ids"]}
    if um.status in ACTIVE:
        if p["complete"]:
            complete(db, um, tpl, now)
        elif p["count"] > 0:
            um.status = "in_progress"
    elif um.status in DONE and not p["complete"]:
        rewards.reverse_rewards(db, user_mission_id=um.id, now=now, reason="A qualifying payment was refunded")
        um.status = "reversed"
        audit(db, actor_user_id=None, action="mission.reversed", entity_type="user_mission", entity_id=um.id,
              meta={"code": tpl.code})
    db.flush()


def complete(db: Session, um: UserMission, tpl: MissionTemplate, now: datetime) -> None:
    um.status, um.completed_at = "completed", now
    campaign = db.get(Campaign, tpl.campaign_id) if tpl.campaign_id else None
    pending = False
    if tpl.reward_points:
        rewards.issue_points(db, user_id=um.user_id, campaign=campaign, user_mission_id=um.id,
                             key=f"um:{um.id}:points", points=tpl.reward_points, title=tpl.title, now=now)
    if tpl.reward_cash_millimes:
        e = rewards.grant_cash(db, user_id=um.user_id, campaign=campaign, user_mission_id=um.id,
                               key=f"um:{um.id}:cash", amount=tpl.reward_cash_millimes, title=tpl.title,
                               hold_hours=tpl.cash_hold_hours, now=now)
        pending = e.status == "pending"
    um.status = "reward_pending" if pending else "issued"
    audit(db, actor_user_id=um.user_id, action="mission.completed", entity_type="user_mission", entity_id=um.id,
          meta={"code": tpl.code})


def process_reversal(db: Session, original: WalletTransfer, now: datetime) -> None:
    """A (partial) refund: candidates that fall below the rule minimum stop counting."""
    db.refresh(original)
    remaining = original.amount_millimes - original.reversed_amount_millimes
    for ev in db.scalars(select(MissionEvent).where(MissionEvent.transfer_id == original.id)).all():
        um = db.get(UserMission, ev.user_mission_id)
        tpl = db.get(MissionTemplate, um.template_id)
        ev.amount_millimes = remaining
        if ev.eligible and not rules.still_eligible_after_refund(tpl.params, remaining):
            ev.reversed = True
        db.flush()
        recompute(db, um, tpl, now)


def mark_status_refresh(db: Session, user: User, now: datetime) -> None:
    """On-demand housekeeping when a user opens their missions: expiry and held-reward release."""
    expire_due(db, user.id, now)
    rewards.release_due(db, now, user_id=user.id)
    for um in db.scalars(select(UserMission).where(UserMission.user_id == user.id,
                                                   UserMission.status == "reward_pending")).all():
        statuses = {e.status for e in db.scalars(select(RewardLedger).where(
            RewardLedger.user_mission_id == um.id, RewardLedger.kind == "cash")).all()}
        if "pending" not in statuses:
            um.status = "issued"


# ------------------------------------------------------------------ read models
def progress_for_transfer(db: Session, t: WalletTransfer, user_id: int) -> list[dict]:
    """Mission outcome of one transfer for one user, rebuilt from stored rows: identical for the
    first response and for any idempotent replay or later receipt view."""
    rows = db.execute(select(MissionEvent, UserMission, MissionTemplate)
                      .join(UserMission, UserMission.id == MissionEvent.user_mission_id)
                      .join(MissionTemplate, MissionTemplate.id == UserMission.template_id)
                      .where(MissionEvent.transfer_id == t.id, UserMission.user_id == user_id)
                      .order_by(MissionEvent.id)).all()
    out = []
    for ev, um, tpl in rows:
        counted = t.id in ((um.meta or {}).get("counted_transfer_ids") or [])
        rewards_ = [rewards.entry_out(e) for e in db.scalars(select(RewardLedger).where(
            RewardLedger.user_mission_id == um.id)).all()] if um.status in DONE + ("reversed",) else []
        out.append({"code": tpl.code, "title": tpl.title, "counted": counted,
                    "reason": _reason_text(ev.eligible, ev.reason, counted) if not ev.reversed
                    else "The payment was refunded, so it no longer counts",
                    "progress": um.progress_count, "target": um.progress_target, "status": um.status,
                    "rewards": rewards_})
    return out


def template_out(t: MissionTemplate, campaign: Campaign | None, now: datetime) -> dict:
    return {"code": t.code, "version": t.version, "title": t.title, "description": t.description,
            "category": t.category, "terms": t.terms, "period": t.period, "automatic": t.auto_enroll,
            "joinable": t.joinable,
            "reward": {"points": t.reward_points, "cash_millimes": t.reward_cash_millimes,
                       "cash_hold_hours": t.cash_hold_hours},
            "window_days": t.params.get("window_days"),
            "sponsor_campaign": campaign.name if campaign else None,
            "funded": bool(campaign and rewards.campaign_live(campaign, now)
                           and (t.reward_cash_millimes == 0 or rewards.remaining_cash(campaign) > 0)),
            "simulated": True}


def enrollment_out(um: UserMission, tpl: MissionTemplate) -> dict:
    return {"id": um.id, "code": tpl.code, "status": um.status, "progress": um.progress_count,
            "target": um.progress_target, "period_key": um.period_key,
            "enrolled_at": um.enrolled_at.isoformat(timespec="seconds") + "Z",
            "deadline": um.window_ends_at.isoformat(timespec="seconds") + "Z" if um.window_ends_at else None,
            "completed_at": um.completed_at.isoformat(timespec="seconds") + "Z" if um.completed_at else None,
            "distinct_days": (um.meta or {}).get("distinct_days"),
            "next_step": _next_step(um, tpl)}


def _next_step(um: UserMission, tpl: MissionTemplate) -> str:
    if um.status in ("issued",):
        return "Done — reward paid"
    if um.status == "reward_pending":
        return "Done — cash reward is on hold for 24 hours, then paid automatically"
    if um.status == "reversed":
        return "A qualifying payment was refunded, so this reward was taken back"
    if um.status == "expired":
        return "This period ended. You can join again"
    left = max(um.progress_target - um.progress_count, 0)
    return {"first_merchant_purchase": "Pay a registered shop at least 5 DT",
            "distinct_day_purchases": f"{left} more day(s) with a grocery payment",
            "everyday_purchases": f"{left} more everyday purchase(s) at different shops or days",
            "first_customer_receipt": "Ask a registered customer to pay you with a sale reference",
            "savings_journey": "Keep saving your monthly amount",
            "matched_savings": "Keep new savings for at least 7 days before the month closes",
            "lesson_completion": "Open the lesson and answer the quiz",
            "daily_learning": f"{left} more day(s) of the daily lesson"}.get(tpl.rule, "Keep going")
