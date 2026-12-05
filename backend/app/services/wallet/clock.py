"""Restricted, monotonic demo clock for Phase 2 services (wallet, missions, rewards, savings).

`now = real UTC now + offset`. Only the demo operator can advance it, only in demo mode,
never backwards. Phase 1 services keep using the real clock. Business dates for savings
periods and mission days are Africa/Tunis calendar dates. Services accept an explicit
`now` so tests can inject time."""

from __future__ import annotations

import calendar
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.core.audit import audit
from app.core.config import get_settings
from app.core.errors import Forbidden, ValidationFailed
from app.core.time import utcnow
from app.models import DemoClock

TUNIS = ZoneInfo("Africa/Tunis")
MAX_TOTAL_OFFSET_DAYS = 3 * 366  # a demo can simulate a few years, not arbitrary dates


def _row(db: Session) -> DemoClock:
    row = db.get(DemoClock, 1)
    if row is None:
        row = DemoClock(id=1, offset_seconds=0)
        db.add(row)
        db.flush()
    return row


def offset(db: Session) -> timedelta:
    row = db.get(DemoClock, 1)
    return timedelta(seconds=row.offset_seconds if row else 0)


def now(db: Session) -> datetime:
    """Phase 2 'now' as naive UTC (repository convention)."""
    return utcnow() + offset(db)


def local_date(dt: datetime) -> date:
    """Africa/Tunis calendar date of a naive-UTC timestamp."""
    return dt.replace(tzinfo=UTC).astimezone(TUNIS).date()


def today(db: Session) -> date:
    return local_date(now(db))


def add_months_clamped(anchor: date, months: int) -> date:
    """Calendar-month anniversary of `anchor` with end-of-month clamping
    (Jan 31 + 1 -> Feb 28/29, + 2 -> Mar 31): never a 30-day approximation."""
    y, m = divmod(anchor.month - 1 + months, 12)
    year, month = anchor.year + y, m + 1
    return date(year, month, min(anchor.day, calendar.monthrange(year, month)[1]))


def advance(db: Session, *, actor_user_id: int, days: int = 0, months: int = 0) -> dict:
    if not get_settings().demo_mode:
        raise Forbidden("The demo clock is disabled outside synthetic demo mode")
    if days < 0 or months < 0 or (days == 0 and months == 0):
        raise ValidationFailed("Advance by a positive number of days or months (the demo clock is monotonic)")
    row = _row(db)
    before = now(db)
    target = before
    if months:
        d = local_date(before)
        shifted = add_months_clamped(d, months)
        target = target + timedelta(days=(shifted - d).days)
    target = target + timedelta(days=days)
    delta = int((target - before).total_seconds())
    if timedelta(seconds=row.offset_seconds + delta) > timedelta(days=MAX_TOTAL_OFFSET_DAYS):
        raise ValidationFailed(f"The demo clock cannot move more than {MAX_TOTAL_OFFSET_DAYS} days ahead")
    row.offset_seconds += delta
    row.updated_at = utcnow()
    row.updated_by_user_id = actor_user_id
    audit(db, actor_user_id=actor_user_id, action="demo.clock_advanced", entity_type="demo_clock", entity_id=1,
          meta={"days": days, "months": months, "offset_seconds": row.offset_seconds})
    db.flush()
    return state(db)


def state(db: Session) -> dict:
    n = now(db)
    off = offset(db)
    return {"demo_now_utc": n.isoformat(timespec="seconds") + "Z", "demo_date_tunis": local_date(n).isoformat(),
            "real_date_tunis": local_date(utcnow()).isoformat(), "offset_days": round(off.total_seconds() / 86400, 2),
            "label": "SIMULATED demo clock: applies to wallet, missions, rewards and savings only"}
