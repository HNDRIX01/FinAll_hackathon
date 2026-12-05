"""Time helpers. All stored timestamps are naive UTC (documented convention), which
keeps SQLite and PostgreSQL behaviour identical. Business event dates are plain dates."""

from __future__ import annotations

from datetime import UTC, date, datetime


def utcnow() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def today() -> date:
    return utcnow().date()


def month_key(d: date) -> str:
    return f"{d.year:04d}-{d.month:02d}"


def add_months(d: date, months: int) -> date:
    y, m = divmod(d.month - 1 + months, 12)
    return date(d.year + y, m + 1, 1)


def month_range(start: date, end: date) -> list[str]:
    """Inclusive list of YYYY-MM keys from start's month to end's month."""
    out: list[str] = []
    cur = date(start.year, start.month, 1)
    last = date(end.year, end.month, 1)
    while cur <= last:
        out.append(month_key(cur))
        cur = add_months(cur, 1)
    return out


def month_bounds(key: str) -> tuple[date, date]:
    y, m = (int(x) for x in key.split("-"))
    first = date(y, m, 1)
    nxt = add_months(first, 1)
    return first, date.fromordinal(nxt.toordinal() - 1)
