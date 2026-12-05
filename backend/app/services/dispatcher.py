"""Single event dispatcher for settled Phase 2 wallet events (plain function, no broker).

Runs inside the caller's DB transaction: canonical-history bridge -> mission evaluation ->
reward issuance, then marks the transfer processed. Because everything commits together and
mission events/reward keys are unique, a retry or refresh can never double count or pay twice.
Server-managed reward transfers are bridged but never evaluated for missions (no recursion)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy.orm import Session

from app.models import WalletTransfer
from app.services.missions import service as missions
from app.services.wallet import bridge


def dispatch_transfer(db: Session, t: WalletTransfer, now: datetime) -> list[dict]:
    if t.dispatch_status == "processed":
        return []
    bridge.post_canonical(db, t)
    progress: list[dict] = []
    if t.kind == "payment":
        progress = missions.process_settled_payment(db, t, now)
    t.dispatch_status, t.dispatched_at = "processed", now
    db.flush()
    return progress


def dispatch_reversal(db: Session, original: WalletTransfer, reversal: WalletTransfer, now: datetime) -> None:
    if reversal.dispatch_status == "processed":
        return
    bridge.post_canonical(db, reversal)
    missions.process_reversal(db, original, now)
    reversal.dispatch_status, reversal.dispatched_at = "processed", now
    db.flush()
