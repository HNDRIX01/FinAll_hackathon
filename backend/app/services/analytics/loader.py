"""Load a merchant's canonical history into pure analytics inputs (owner-scoped)."""

from __future__ import annotations

from collections import defaultdict
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    CanonicalEvent,
    CoveragePeriod,
    EventEvidence,
    Evidence,
    Merchant,
    Obligation,
    PaymentAllocation,
    RecurringObligation,
    ReviewFlag,
)
from app.services.analytics.engine import (
    AnalyticsInputs,
    CoverageRow,
    EventRow,
    FlagRow,
    ObligationRow,
    ProfileRow,
    RecurringRow,
    compute,
)


def load_inputs(db: Session, merchant_id: int) -> AnalyticsInputs:
    m = db.get(Merchant, merchant_id)
    events = db.scalars(select(CanonicalEvent).where(CanonicalEvent.merchant_id == merchant_id)).all()
    best: dict[int, tuple[int, str]] = {}
    rows = db.execute(
        select(EventEvidence.event_id, Evidence.adjusted_confidence, Evidence.tier_code)
        .join(Evidence, Evidence.id == EventEvidence.evidence_id)
        .where(Evidence.merchant_id == merchant_id, Evidence.review_status == "accepted",
               EventEvidence.role.in_(("primary", "corroborating")))
    ).all()
    for event_id, conf, tier in rows:
        if conf is not None and (event_id not in best or conf > best[event_id][0]):
            best[event_id] = (conf, tier)
    ev_rows = [EventRow(id=e.id, kind=e.kind, category=e.category, flow=e.flow, amount=e.amount_millimes,
                        event_date=e.event_date, status=e.status, state=e.canonical_state, confidence=e.confidence,
                        verified=e.independently_verified, best_tier=best.get(e.id, (None, None))[1],
                        simulated=e.simulated) for e in events]

    # Only allocations from accepted payment events count.
    allocs: dict[int, list[tuple[int, date]]] = defaultdict(list)
    for a, state in db.execute(
        select(PaymentAllocation, CanonicalEvent.canonical_state)
        .join(CanonicalEvent, CanonicalEvent.id == PaymentAllocation.payment_event_id)
        .join(Obligation, Obligation.id == PaymentAllocation.obligation_id)
        .where(Obligation.merchant_id == merchant_id)
    ).all():
        if state == "accepted":
            allocs[a.obligation_id].append((a.amount_millimes, a.paid_date))
    obligations = [ObligationRow(id=o.id, reference=o.reference, namespace=o.counterparty_namespace,
                                 due_date=o.due_date, amount_due=o.amount_due_millimes, state=o.canonical_state,
                                 allocations=tuple(allocs.get(o.id, [])))
                   for o in db.scalars(select(Obligation).where(Obligation.merchant_id == merchant_id)).all()]
    recurring = [RecurringRow(r.label, r.category, r.monthly_amount_millimes, r.start_date, r.end_date,
                              r.included_in_recorded_outflows)
                 for r in db.scalars(select(RecurringObligation).where(
                     RecurringObligation.merchant_id == merchant_id)).all()]
    coverage = [CoverageRow(c.scope, c.level, c.date_from, c.date_to, c.completeness)
                for c in db.scalars(select(CoveragePeriod).where(CoveragePeriod.merchant_id == merchant_id)).all()]
    flags = [FlagRow(f.id, f.rule_code, f.severity, f.status)
             for f in db.scalars(select(ReviewFlag).where(ReviewFlag.merchant_id == merchant_id)).all()]
    profile = ProfileRow(sector=m.sector, is_seasonal=m.is_seasonal,
                         expenses_complete_reviewed=m.expenses_complete_reviewed,
                         obligations_complete_reviewed=m.obligations_complete_reviewed)
    return AnalyticsInputs(profile=profile, events=ev_rows, obligations=obligations, recurring=recurring,
                           coverage=coverage, flags=flags)


def analytics_for(db: Session, merchant_id: int, period_from: date, period_to: date, as_of: date) -> dict:
    return compute(load_inputs(db, merchant_id), period_from, period_to, as_of)
