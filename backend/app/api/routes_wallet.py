"""Inclusion Pay (SIMULATED): wallet, registered-recipient directory, send, receive info,
receipts and owner-initiated refunds. Identity, sender, category and amounts of rewards are
always server-resolved; the client never supplies them."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Header, Query, Response
from pydantic import Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.base import InModel
from app.core.database import get_db
from app.core.deps import Actor, require_merchant
from app.core.errors import NotFound, ValidationFailed
from app.models import RewardLedger, SavingsGoal, WalletAccount, WalletTransfer
from app.services import dispatcher
from app.services.missions import catalog, rewards
from app.services.missions import service as missions
from app.services.savings import service as savings
from app.services.wallet import clock, transfers

router = APIRouter()


def wallet_summary(db: Session, actor: Actor) -> dict:
    now = clock.now(db)
    acc = transfers.ensure_user_account(db, actor.user)
    rewards.release_due(db, now, user_id=actor.id)
    for g in db.scalars(select(SavingsGoal).where(SavingsGoal.user_id == actor.id,
                                                  SavingsGoal.status.in_(("active", "paused")))).all():
        savings.evaluate_goal(db, g, now)
    db.refresh(acc)
    saved = int(db.scalar(select(func.coalesce(func.sum(SavingsGoal.balance_millimes), 0))
                          .where(SavingsGoal.user_id == actor.id)) or 0)
    pending = int(db.scalar(select(func.coalesce(func.sum(RewardLedger.cash_millimes), 0))
                            .where(RewardLedger.user_id == actor.id, RewardLedger.kind == "cash",
                                   RewardLedger.status == "pending")) or 0)
    points = rewards.points_balance(db, actor.id)
    recent = db.scalars(select(WalletTransfer).where(or_(WalletTransfer.sender_account_id == acc.id,
                                                         WalletTransfer.recipient_account_id == acc.id))
                        .order_by(WalletTransfer.id.desc()).limit(5)).all()
    return {
        "account": {"id": acc.id, "public_id": acc.public_id, "display_name": acc.display_name,
                    "category": acc.category},
        "spendable_millimes": acc.balance_millimes,
        "savings_millimes": saved,
        "total_assets_millimes": acc.balance_millimes + saved,  # rewards already in spendable; points are not money
        "pending_rewards_millimes": pending,
        "reward_reversal_due_millimes": acc.reward_reversal_due_millimes,
        "points": points, **catalog.level_for(points),
        "recent": [transfers.transfer_out(db, t, acc.id) for t in recent],
        "demo_date": clock.local_date(now).isoformat(),
        "label": "SIMULATED wallet with synthetic demo funds; no real money",
    }


@router.get("/wallet/me")
def wallet_me(actor: Actor = Depends(require_merchant), db: Session = Depends(get_db)) -> dict:
    out = wallet_summary(db, actor)
    db.commit()
    return out


@router.get("/wallet/recipients")
def recipients(query: str | None = Query(None, max_length=40), actor: Actor = Depends(require_merchant),
               db: Session = Depends(get_db)) -> list[dict]:
    acc = transfers.ensure_user_account(db, actor.user)
    out = transfers.directory(db, viewer=acc, query=query)
    db.commit()
    return out


class TransferIn(InModel):
    recipient_id: int
    amount_millimes: int = Field(gt=0, le=transfers.MAX_TRANSFER_MILLIMES)
    reference: str | None = Field(None, max_length=60)
    note: str | None = Field(None, max_length=140)


@router.post("/wallet/transfers", status_code=201)
def send(body: TransferIn, response: Response, idempotency_key: str = Header(..., alias="Idempotency-Key"),
         actor: Actor = Depends(require_merchant), db: Session = Depends(get_db)) -> dict:
    now = clock.now(db)
    acc = transfers.ensure_user_account(db, actor.user)
    recipient = db.get(WalletAccount, body.recipient_id)
    if recipient is None or recipient.kind not in ("user", "directory") or not recipient.discoverable:
        raise NotFound("Recipient not found")
    t, created = transfers.create_transfer(db, sender=acc, recipient_id=recipient.id,
                                           amount_millimes=body.amount_millimes, kind="payment",
                                           idempotency_key=idempotency_key, now=now, reference=body.reference,
                                           note=body.note, initiated_by_user_id=actor.id)
    if created:
        dispatcher.dispatch_transfer(db, t, now)
    else:
        response.status_code = 200
    db.commit()
    db.refresh(acc)
    return {"receipt": transfers.transfer_out(db, t, acc.id), "replayed": not created,
            "mission_progress": missions.progress_for_transfer(db, t, actor.id),
            "spendable_millimes": acc.balance_millimes}


@router.get("/wallet/transfers")
def history(limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0),
            actor: Actor = Depends(require_merchant), db: Session = Depends(get_db)) -> dict:
    acc = transfers.ensure_user_account(db, actor.user)
    q = select(WalletTransfer).where(or_(WalletTransfer.sender_account_id == acc.id,
                                         WalletTransfer.recipient_account_id == acc.id))
    total = db.scalar(select(func.count()).select_from(q.subquery()))
    rows = db.scalars(q.order_by(WalletTransfer.id.desc()).offset(offset).limit(limit)).all()
    db.commit()
    return {"total": total, "items": [transfers.transfer_out(db, t, acc.id) for t in rows]}


@router.get("/wallet/transfers/{transfer_id}")
def receipt(transfer_id: int, actor: Actor = Depends(require_merchant), db: Session = Depends(get_db)) -> dict:
    acc = transfers.ensure_user_account(db, actor.user)
    t = transfers.own_transfer(db, acc, transfer_id)
    db.commit()
    return {"receipt": transfers.transfer_out(db, t, acc.id),
            "mission_progress": missions.progress_for_transfer(db, t, actor.id)}


@router.get("/wallet/receive-info")
def receive_info(amount_millimes: int | None = Query(None, gt=0, le=transfers.MAX_TRANSFER_MILLIMES),
                 actor: Actor = Depends(require_merchant), db: Session = Depends(get_db)) -> dict:
    acc = transfers.ensure_user_account(db, actor.user)
    db.commit()
    return {"public_id": acc.public_id, "display_name": acc.display_name,
            "requested_amount_millimes": amount_millimes,
            "how_it_works": ("Share your Inclusion ID with another demo user. A registered customer paying you "
                             "for a sale should add the sale reference. Incoming money appears in your history."),
            "simulated": True, "label": "SIMULATED: no live payment link or real QR payment"}


class RefundIn(InModel):
    amount_millimes: int = Field(gt=0, le=transfers.MAX_TRANSFER_MILLIMES)
    note: str | None = Field(None, max_length=140)


@router.post("/wallet/transfers/{transfer_id}/refund", status_code=201)
def refund(transfer_id: int, body: RefundIn, response: Response,
           idempotency_key: str = Header(..., alias="Idempotency-Key"),
           actor: Actor = Depends(require_merchant), db: Session = Depends(get_db)) -> dict:
    """The recipient of a payment (e.g. a merchant) refunds (part of) it to the payer."""
    now = clock.now(db)
    acc = transfers.ensure_user_account(db, actor.user)
    original = transfers.own_transfer(db, acc, transfer_id)
    if original.recipient_account_id != acc.id:
        raise ValidationFailed("Only the recipient of a payment can refund it", code="not_the_recipient")
    rev, created = transfers.reverse(db, original=original, amount_millimes=body.amount_millimes,
                                     idempotency_key=idempotency_key, now=now, initiated_by_user_id=actor.id,
                                     note=body.note)
    if created:
        dispatcher.dispatch_reversal(db, original, rev, now)
    else:
        response.status_code = 200
    db.commit()
    return {"receipt": transfers.transfer_out(db, rev, acc.id), "replayed": not created}
