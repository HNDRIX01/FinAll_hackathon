"""Canonical-history bridge: settled wallet transfers -> Phase 1 canonical events.

Only the side(s) linked to a merchant account get an event, posted through the Phase 1
`Poster` (same dedup/reconciliation rules) as a trusted SIMULATED app event: source
confidence 100 *within the simulation*. That proves the transfer happened in the demo
ledger, not that real-world trade or creditworthiness is verified.

Mapping (PHASE_2.md section 3):
* demo funding (opening balance, authorized top-up) -> not posted (synthetic scaffolding)
* person-to-person -> `transfer` (p2p_transfer_in / p2p_transfer_out), never revenue
* grocery / food purchase -> `payment` everyday_purchase (personal spending, not operating outflow)
* supplier payment -> `payment` supplier_payment (operating outflow; allocated to an accepted
  obligation when the reference matches its invoice reference)
* utility bill -> `payment` utility_bill (household/uncertain: not an operating outflow)
* customer sale (registered customer + reference) -> `sale` app_sale (revenue and cash receipt once)
* sponsor reward -> `transfer` incentive_reward (never operating revenue)
* refund of a customer sale -> `refund` app_refund (reduces revenue and receipts once)
* other reversals -> `refund` purchase_reversal / transfer_reversal (neutral)"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import CanonicalEvent, Obligation, WalletAccount, WalletTransfer
from app.services.evidence.policy import EvidenceFacts, assess_evidence
from app.services.evidence.posting import EventSpec, Poster, SourceInfo

OUT_MAP = {
    "grocery_purchase": ("payment", "everyday_purchase"),
    "food_purchase": ("payment", "everyday_purchase"),
    "supplier_payment": ("payment", "supplier_payment"),
    "utility_bill": ("payment", "utility_bill"),
    "p2p_transfer": ("transfer", "p2p_transfer_out"),
    "reward_recovery": ("transfer", "incentive_reward_recovery"),
}
IN_MAP = {
    "customer_sale": ("sale", "app_sale"),
    "p2p_transfer": ("transfer", "p2p_transfer_in"),
    "sponsor_reward": ("transfer", "incentive_reward"),
}


def _source() -> SourceInfo:
    facts = EvidenceFacts(source_kind="app_settled", trusted_server_event=True)
    return SourceInfo(source_kind="app_settled", assessment=assess_evidence(facts), simulated=True)


def _post(db: Session, account: WalletAccount, t: WalletTransfer, side: str, kind: str, category: str,
          counterparty: WalletAccount, reverses_event_id: int | None = None) -> CanonicalEvent:
    flow = "out" if side == "out" else "in"
    spec = EventSpec(kind=kind, category=category, flow=flow, amount_millimes=t.amount_millimes,
                     event_date=t.local_date, status="settled", namespace="wallet", ref=f"{t.public_ref}:{side}",
                     settlement_ref=t.reference, simulated=True, reverses_event_id=reverses_event_id,
                     description=f"SIMULATED wallet {t.classification.replace('_', ' ')} "
                                 f"{'to' if side == 'out' else 'from'} {counterparty.display_name}")
    return Poster(db, account.merchant_id, t.initiated_by_user_id).post(spec, _source())


def post_canonical(db: Session, t: WalletTransfer) -> None:
    if t.kind in ("opening_funds", "demo_topup"):
        return
    sender = db.get(WalletAccount, t.sender_account_id)
    recipient = db.get(WalletAccount, t.recipient_account_id)
    original = db.get(WalletTransfer, t.reverses_transfer_id) if t.reverses_transfer_id else None

    if sender.merchant_id and t.sender_event_id is None:
        if t.kind == "reversal":
            was_sale = original is not None and original.classification == "customer_sale"
            kind, category = ("refund", "app_refund") if was_sale else ("refund", "transfer_reversal")
            ev = _post(db, sender, t, "out", kind, category, recipient,
                       reverses_event_id=original.recipient_event_id if original else None)
        elif t.classification in OUT_MAP:
            kind, category = OUT_MAP[t.classification]
            ev = _post(db, sender, t, "out", kind, category, recipient)
            if t.classification == "supplier_payment" and t.reference:
                _allocate_obligation(db, sender, ev, t)
        else:
            ev = None
        t.sender_event_id = ev.id if ev else None

    if recipient.merchant_id and t.recipient_event_id is None:
        if t.kind == "reversal":
            ev = _post(db, recipient, t, "in", "refund", "purchase_reversal", sender,
                       reverses_event_id=original.sender_event_id if original else None)
        elif t.classification in IN_MAP:
            kind, category = IN_MAP[t.classification]
            ev = _post(db, recipient, t, "in", kind, category, sender)
        else:
            ev = None
        t.recipient_event_id = ev.id if ev else None
    db.flush()


def _allocate_obligation(db: Session, account: WalletAccount, event: CanonicalEvent, t: WalletTransfer) -> None:
    """Link a supplier payment to an existing accepted obligation with the same invoice reference."""
    ob = db.scalar(select(Obligation).where(Obligation.merchant_id == account.merchant_id,
                                            Obligation.reference == t.reference,
                                            Obligation.canonical_state == "accepted"))
    if ob is None:
        return
    event.obligation_id = ob.id
    Poster(db, account.merchant_id, t.initiated_by_user_id).allocate_payment(
        ob, event, t.amount_millimes, t.local_date)
