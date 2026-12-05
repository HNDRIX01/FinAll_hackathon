"""Portfolio-level deterministic review signals (not fraud findings)."""

from __future__ import annotations

from collections import defaultdict
from statistics import median

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.time import month_key
from app.models import CanonicalEvent
from app.services.evidence.flags import raise_flag

SPIKE_MULTIPLIER = 3.0
SPIKE_MIN_BASELINE_MONTHS = 3


def run_portfolio_rules(db: Session, merchant_id: int) -> list[int]:
    return _revenue_spikes(db, merchant_id)


def _revenue_spikes(db: Session, merchant_id: int) -> list[int]:
    events = db.scalars(select(CanonicalEvent).where(
        CanonicalEvent.merchant_id == merchant_id, CanonicalEvent.kind == "sale",
        CanonicalEvent.canonical_state == "accepted",
        CanonicalEvent.status.in_(("delivered", "settled")))).all()
    monthly: dict[str, int] = defaultdict(int)
    for e in events:
        monthly[month_key(e.event_date)] += e.amount_millimes
    ids = []
    months = sorted(monthly)
    for i, m in enumerate(months):
        baseline = [monthly[x] for x in months[max(0, i - 6):i]]
        if len(baseline) < SPIKE_MIN_BASELINE_MONTHS:
            continue
        med = median(baseline)
        if med > 0 and monthly[m] > SPIKE_MULTIPLIER * med:
            f = raise_flag(db, merchant_id=merchant_id, rule_code="REVENUE_SPIKE",
                           explanation=(f"Revenue in {m} ({monthly[m]} millimes) exceeds {SPIKE_MULTIPLIER:g}x the "
                                        f"median of the previous months ({int(med)}). Review signal only; "
                                        "seasonality or growth can explain it."),
                           dedup_key=f"SPIKE:{m}", details={"month": m, "revenue_millimes": monthly[m],
                                                           "baseline_median_millimes": int(med)})
            ids.append(f.id)
    return ids
