"""SIMULATED wallet transfers (synthetic funds; not a bank, e-money or payment rail).

Guarantees:
* amounts are positive integer millimes, capped for the demo;
* the sender is always the authenticated caller's account (or, for restricted demo scenario
  actions, a server-owned directory account); recipient and business category are resolved
  by the server, never taken from the payer;
* debit and credit happen in the same DB transaction; the debit is a conditional update
  (`balance >= amount`), so concurrent requests can never overdraw an account;
* the idempotency key is unique per sender: same key + same payload returns the original
  receipt, a different payload is a 409 conflict;
* transfers are append-only; a reversal is a new transfer referencing the original and the
  cumulative reversed amount can never exceed the original.
Rejected requests raise before anything is committed, so they leave no effect."""

from __future__ import annotations

import hashlib
import json
import secrets
from datetime import datetime

from sqlalchemy import or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import Conflict, Forbidden, NotFound, ValidationFailed
from app.models import User, WalletAccount, WalletTransfer
from app.services.wallet import clock

MAX_TRANSFER_MILLIMES = 5_000_000  # 5,000 DT synthetic cap per transfer
CATEGORY_LABELS = {
    "GROCERY": "Grocery", "SUPPLIER": "Supplier", "FOOD": "Food & café", "UTILITY": "Utility bill",
    "PERSON": "Person", "MERCHANT": "Inclusion user", "SPONSOR": "Sponsor reward pool", "SYSTEM": "Demo funding",
}
CLASSIFICATION_LABELS = {
    "grocery_purchase": "Grocery purchase", "food_purchase": "Food purchase", "supplier_payment": "Supplier payment",
    "utility_bill": "Utility bill", "p2p_transfer": "Transfer to a person", "customer_sale": "Customer payment for a sale",
    "demo_funding": "Demo funds (synthetic)", "sponsor_reward": "Reward from a sponsor (simulated)",
    "reward_recovery": "Reward returned after a refund", "reversal": "Refund / reversal",
}
PAYMENT_KINDS = {"payment"}
FUNDING_KINDS = {"opening_funds", "demo_topup"}


def _new_ref(prefix: str) -> str:
    return f"{prefix}-{secrets.token_hex(5).upper()}"


def _payload_hash(payload: dict) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()


# ------------------------------------------------------------------ accounts and directory
def ensure_user_account(db: Session, user: User) -> WalletAccount:
    """Every ordinary (merchant-role) user has one simulated wallet account, created with a zero
    balance on first use. Other roles have no wallet."""
    if user.role != "merchant":
        raise Forbidden("Only individual/merchant users have a simulated wallet")
    acc = db.scalar(select(WalletAccount).where(WalletAccount.owner_user_id == user.id))
    if acc is None:
        acc = WalletAccount(public_id=_new_ref("INC"), display_name=user.display_name.split(" (")[0],
                            category="MERCHANT", kind="user", owner_user_id=user.id, merchant_id=user.merchant_id,
                            balance_millimes=0)
        db.add(acc)
        db.flush()
    return acc


def directory(db: Session, *, viewer: WalletAccount, query: str | None = None, limit: int = 50) -> list[dict]:
    """Registered recipients. Exposes only id, public id, name and category: never balances."""
    q = select(WalletAccount).where(WalletAccount.enabled.is_(True), WalletAccount.discoverable.is_(True),
                                    WalletAccount.kind.in_(("user", "directory")), WalletAccount.id != viewer.id)
    if query:
        like = f"%{query.strip()[:40]}%"
        q = q.where(or_(WalletAccount.display_name.ilike(like), WalletAccount.public_id.ilike(like)))
    rows = db.scalars(q.order_by(WalletAccount.kind.desc(), WalletAccount.display_name).limit(limit)).all()
    return [recipient_out(a) for a in rows]


def recipient_out(a: WalletAccount) -> dict:
    return {"id": a.id, "public_id": a.public_id, "display_name": a.display_name, "category": a.category,
            "category_label": CATEGORY_LABELS.get(a.category, a.category),
            "kind": "registered business (demo)" if a.kind == "directory" and a.category != "PERSON"
            else "person (demo)" if a.category == "PERSON" else "Inclusion user (demo)",
            "simulated": True}


# ------------------------------------------------------------------ classification
def classify(kind: str, sender: WalletAccount, recipient: WalletAccount, reference: str | None) -> str:
    if kind in FUNDING_KINDS:
        return "demo_funding"
    if kind == "reward_payout":
        return "sponsor_reward"
    if kind == "reward_recovery":
        return "reward_recovery"
    if kind == "reversal":
        return "reversal"
    if recipient.kind == "directory":
        return {"GROCERY": "grocery_purchase", "FOOD": "food_purchase", "SUPPLIER": "supplier_payment",
                "UTILITY": "utility_bill"}.get(recipient.category, "p2p_transfer")
    # Incoming to a user account: a sale only when a server-registered customer pays a merchant with a
    # reference. Anything else is a transfer, never presumed revenue.
    if (sender.kind == "directory" and sender.category == "PERSON" and sender.verified_customer
            and reference and recipient.merchant_id):
        return "customer_sale"
    return "p2p_transfer"


# ------------------------------------------------------------------ core transfer
def _lock(db: Session, ids: list[int]) -> None:
    """Lock both accounts in a stable order (no-op on SQLite, row locks on PostgreSQL)."""
    db.execute(select(WalletAccount.id).where(WalletAccount.id.in_(sorted(set(ids))))
               .order_by(WalletAccount.id).with_for_update())


def _debit(db: Session, account_id: int, amount: int) -> bool:
    res = db.execute(update(WalletAccount)
                     .where(WalletAccount.id == account_id, WalletAccount.balance_millimes >= amount)
                     .values(balance_millimes=WalletAccount.balance_millimes - amount)
                     .execution_options(synchronize_session=False))
    return res.rowcount == 1


def _credit(db: Session, account_id: int, amount: int) -> None:
    db.execute(update(WalletAccount).where(WalletAccount.id == account_id)
               .values(balance_millimes=WalletAccount.balance_millimes + amount)
               .execution_options(synchronize_session=False))


def create_transfer(db: Session, *, sender: WalletAccount, recipient_id: int, amount_millimes: int, kind: str,
                    idempotency_key: str, now: datetime, reference: str | None = None, note: str | None = None,
                    initiated_by_user_id: int | None = None, reverses: WalletTransfer | None = None,
                    ) -> tuple[WalletTransfer, bool]:
    """Settle a transfer immediately (demo). Returns (transfer, created). Caller commits."""
    if not idempotency_key or len(idempotency_key) > 80:
        raise ValidationFailed("An Idempotency-Key (1-80 characters) is required")
    reference = (reference or "").strip()[:60] or None
    note = (note or "").strip()[:140] or None
    payload = {"recipient_id": recipient_id, "amount_millimes": amount_millimes, "kind": kind,
               "reference": reference, "note": note, "reverses": reverses.id if reverses else None}
    phash = _payload_hash(payload)
    existing = db.scalar(select(WalletTransfer).where(WalletTransfer.sender_account_id == sender.id,
                                                      WalletTransfer.idempotency_key == idempotency_key))
    if existing:
        if existing.payload_hash != phash:
            raise Conflict("Idempotency key already used with a different payload")
        return existing, False

    if not isinstance(amount_millimes, int) or amount_millimes <= 0:
        raise ValidationFailed("amount_millimes must be a positive integer")
    if amount_millimes > MAX_TRANSFER_MILLIMES:
        raise ValidationFailed(f"amount_millimes exceeds the synthetic demo cap of {MAX_TRANSFER_MILLIMES}")
    recipient = db.get(WalletAccount, recipient_id)
    if recipient is None or recipient.kind not in ("user", "directory", "sponsor_pool"):
        raise NotFound("Recipient not found")
    if not recipient.enabled:
        raise ValidationFailed("Recipient account is disabled", code="recipient_disabled")
    if recipient.id == sender.id:
        raise ValidationFailed("You cannot send money to your own account; use Save for your savings",
                               code="self_transfer")
    if not sender.enabled:
        raise Forbidden("Sender account is disabled")

    t = WalletTransfer(public_ref=_new_ref("TRF"), sender_account_id=sender.id, recipient_account_id=recipient.id,
                       amount_millimes=amount_millimes, kind=kind, status="settled", idempotency_key=idempotency_key,
                       payload_hash=phash, reference=reference, note=note, sender_category=sender.category,
                       recipient_category=recipient.category,
                       classification=classify(kind, sender, recipient, reference),
                       reverses_transfer_id=reverses.id if reverses else None,
                       initiated_by_user_id=initiated_by_user_id, created_at=now, local_date=clock.local_date(now))
    db.add(t)
    try:
        db.flush()  # the unique (sender, key) constraint settles parallel duplicates first
    except IntegrityError:
        db.rollback()
        again = db.scalar(select(WalletTransfer).where(WalletTransfer.sender_account_id == sender.id,
                                                       WalletTransfer.idempotency_key == idempotency_key))
        if again and again.payload_hash == phash:
            return again, False
        raise Conflict("Idempotency key already used with a different payload") from None
    _lock(db, [sender.id, recipient.id])
    if not _debit(db, sender.id, amount_millimes):
        raise ValidationFailed("Insufficient balance for this payment", code="insufficient_funds")
    _credit(db, recipient.id, amount_millimes)
    if reverses is not None:
        res = db.execute(update(WalletTransfer)
                         .where(WalletTransfer.id == reverses.id,
                                WalletTransfer.reversed_amount_millimes + amount_millimes <= reverses.amount_millimes)
                         .values(reversed_amount_millimes=WalletTransfer.reversed_amount_millimes + amount_millimes)
                         .execution_options(synchronize_session=False))
        if res.rowcount != 1:
            raise ValidationFailed("Refunds would exceed the original payment amount", code="reversal_exceeds_original")
        db.expire(reverses, ["reversed_amount_millimes"])
    db.expire(sender, ["balance_millimes"])
    db.expire(recipient, ["balance_millimes"])
    db.flush()
    return t, True


def reverse(db: Session, *, original: WalletTransfer, amount_millimes: int, idempotency_key: str, now: datetime,
            initiated_by_user_id: int | None, note: str | None = None) -> tuple[WalletTransfer, bool]:
    """Refund (part of) a settled payment: money goes back from the original recipient to the sender."""
    if original.kind != "payment":
        raise ValidationFailed("Only payments can be refunded")
    remaining = original.amount_millimes - original.reversed_amount_millimes
    if amount_millimes > remaining:
        # Allow an idempotent replay of an already-applied refund before rejecting.
        refund_sender = db.get(WalletAccount, original.recipient_account_id)
        prior = db.scalar(select(WalletTransfer).where(WalletTransfer.sender_account_id == refund_sender.id,
                                                       WalletTransfer.idempotency_key == idempotency_key))
        if prior is None:
            raise ValidationFailed("Refunds would exceed the original payment amount",
                                   code="reversal_exceeds_original")
    refund_sender = db.get(WalletAccount, original.recipient_account_id)
    return create_transfer(db, sender=refund_sender, recipient_id=original.sender_account_id,
                           amount_millimes=amount_millimes, kind="reversal", idempotency_key=idempotency_key,
                           now=now, reference=original.public_ref, note=note,
                           initiated_by_user_id=initiated_by_user_id, reverses=original)


# ------------------------------------------------------------------ read models
def transfer_out(db: Session, t: WalletTransfer, viewer_account_id: int | None) -> dict:
    sender = db.get(WalletAccount, t.sender_account_id)
    recipient = db.get(WalletAccount, t.recipient_account_id)
    direction = "out" if viewer_account_id == sender.id else "in" if viewer_account_id == recipient.id else None
    counterparty = recipient if direction == "out" else sender
    return {
        "id": t.id, "transaction_id": t.public_ref, "kind": t.kind, "status": t.status,
        "direction": direction, "amount_millimes": t.amount_millimes,
        "sender": {"display_name": sender.display_name, "public_id": sender.public_id,
                   "category_label": CATEGORY_LABELS.get(sender.category, sender.category)},
        "recipient": {"display_name": recipient.display_name, "public_id": recipient.public_id,
                      "category_label": CATEGORY_LABELS.get(recipient.category, recipient.category)},
        "counterparty_name": counterparty.display_name,
        "classification": t.classification,
        "classification_label": CLASSIFICATION_LABELS.get(t.classification, t.classification),
        "reference": t.reference, "note": t.note,
        "timestamp": t.created_at.isoformat(timespec="seconds") + "Z", "date": t.local_date.isoformat(),
        "reversed_amount_millimes": t.reversed_amount_millimes, "reverses_transfer_id": t.reverses_transfer_id,
        "simulated": True, "label": "SIMULATED transfer of synthetic demo funds; no real money moved",
    }


def own_transfer(db: Session, account: WalletAccount, transfer_id: int) -> WalletTransfer:
    t = db.get(WalletTransfer, transfer_id)
    if t is None or account.id not in (t.sender_account_id, t.recipient_account_id):
        raise NotFound("Transfer not found")
    return t
