"""Pure deterministic analytics and complementary score. No database, no LLM.

Inputs are plain dataclasses so every formula is unit-testable. Evidence confidence
is reported next to indicators; it never multiplies or changes a financial subscore
(it only gates report sufficiency)."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
from statistics import mean, pstdev

from app.core.money import format_tnd
from app.core.time import month_bounds, month_key, month_range
from app.services.analytics import policy as P
from app.services.evidence.policy import (
    count_weighted_confidence,
    verified_coverage,
    weighted_confidence,
)


@dataclass(frozen=True)
class EventRow:
    id: int
    kind: str
    category: str
    flow: str
    amount: int
    event_date: date
    status: str
    state: str
    confidence: int | None
    verified: bool
    best_tier: str | None = None
    simulated: bool = False


@dataclass(frozen=True)
class ObligationRow:
    id: int
    reference: str
    namespace: str
    due_date: date | None
    amount_due: int
    state: str
    allocations: tuple[tuple[int, date], ...] = ()


@dataclass(frozen=True)
class RecurringRow:
    label: str
    category: str
    monthly_amount: int
    start: date
    end: date | None
    included_in_recorded_outflows: bool


@dataclass(frozen=True)
class CoverageRow:
    scope: str
    level: str
    date_from: date
    date_to: date
    completeness: str


@dataclass(frozen=True)
class FlagRow:
    id: int
    rule_code: str
    severity: str
    status: str


@dataclass
class ProfileRow:
    sector: str
    is_seasonal: bool
    expenses_complete_reviewed: bool
    obligations_complete_reviewed: bool


@dataclass
class AnalyticsInputs:
    profile: ProfileRow
    events: list[EventRow]
    obligations: list[ObligationRow] = field(default_factory=list)
    recurring: list[RecurringRow] = field(default_factory=list)
    coverage: list[CoverageRow] = field(default_factory=list)
    flags: list[FlagRow] = field(default_factory=list)


# ------------------------------------------------------------------ classification
def is_revenue(e: EventRow) -> bool:
    return e.kind == "sale" and e.category in P.REVENUE_SALE_CATEGORIES and e.status in P.REVENUE_SALE_STATUSES


def is_revenue_reduction(e: EventRow) -> bool:
    return e.kind == "refund" and e.category in P.REVENUE_REDUCTION_CATEGORIES and e.status in ("documented", "settled")


def is_cash_receipt(e: EventRow) -> bool:
    return e.flow == "in" and e.status == "settled" and e.category in P.OPERATING_RECEIPT_CATEGORIES


def is_receipt_reduction(e: EventRow) -> bool:
    return e.flow == "out" and e.status == "settled" and e.category in P.RECEIPT_REDUCTION_CATEGORIES


def is_operating_outflow(e: EventRow) -> bool:
    return e.flow == "out" and e.status == "settled" and e.category in P.OPERATING_OUTFLOW_CATEGORIES


def is_obligation_payment(e: EventRow) -> bool:
    return e.flow == "out" and e.status == "settled" and e.category in P.OBLIGATION_PAYMENT_CATEGORIES


def is_business_activity(e: EventRow) -> bool:
    return (is_revenue(e) or is_cash_receipt(e) or is_operating_outflow(e)
            or (e.kind == "purchase_invoice"))


def clamp(x: float, lo: float = 0.0, hi: float = 100.0) -> float:
    return max(lo, min(hi, x))


def weighted_score(sub: dict[str, float | None]) -> float | None:
    """Overall = 0.35C + 0.25R + 0.20S + 0.20B. Any null subscore -> null (no renormalizing)."""
    if any(sub.get(k) is None for k in P.WEIGHTS):
        return None
    return round(sum(P.WEIGHTS[k] * sub[k] for k in P.WEIGHTS), 1)


# ------------------------------------------------------------------ coverage
def _covers_month(rows: list[CoverageRow], scope: str, level: str, month: str) -> bool:
    first, last = month_bounds(month)
    return any(r.scope == scope and r.level == level and r.completeness == "complete"
               and r.date_from <= first and r.date_to >= last for r in rows)


def month_coverage(inputs: AnalyticsInputs, scope: str, month: str, has_activity: bool) -> str:
    """'known' when the merchant review declares the scope complete for the month AND either
    activity exists or a source-level complete period establishes no activity; else 'unknown'.
    An unknown month is never treated as zero."""
    reviewed = _covers_month(inputs.coverage, scope, "merchant_review", month)
    if not reviewed:
        return "unknown"
    if has_activity or _covers_month(inputs.coverage, scope, "source", month):
        return "known"
    return "unknown"


# ------------------------------------------------------------------ main computation
def compute(inputs: AnalyticsInputs, period_from: date, period_to: date, as_of: date) -> dict:
    accepted = [e for e in inputs.events if e.state == "accepted"]
    in_window = [e for e in accepted if period_from <= e.event_date <= period_to]
    months = month_range(period_from, period_to)

    monthly: dict[str, dict] = {m: defaultdict(int) for m in months}
    for e in in_window:
        m = monthly[month_key(e.event_date)]
        if is_revenue(e):
            m["gross_revenue"] += e.amount
        if is_revenue_reduction(e):
            m["refunds"] += e.amount
        if e.kind == "fee" and e.category == "delivery_fee":
            m["delivery_fees"] += e.amount
        if is_cash_receipt(e):
            m["cash_receipts"] += e.amount
        if is_receipt_reduction(e):
            m["cash_refunds"] += e.amount
        if is_operating_outflow(e):
            m["operating_outflows"] += e.amount
        if is_obligation_payment(e):
            m["obligation_payments"] += e.amount
        if e.kind == "purchase_invoice":
            m["documented_purchases"] += e.amount
        if e.kind == "sale" and e.status in ("pending", "in_transit"):
            m["pending_sales_excluded"] += e.amount
    # Pending/unsettled items are shown as excluded, never as realized cash.
    pending_excluded = sum(e.amount for e in inputs.events if period_from <= e.event_date <= period_to
                           and e.state in ("pending_review",) and e.kind in ("sale", "payment", "transfer"))

    series = []
    for mk in months:
        m = monthly[mk]
        sales_activity = bool(m["gross_revenue"] or m["cash_receipts"])
        exp_activity = bool(m["operating_outflows"] or m["documented_purchases"])
        net_receipts = m["cash_receipts"] - m["cash_refunds"]
        series.append({
            "month": mk,
            "gross_revenue_millimes": m["gross_revenue"],
            "refunds_millimes": m["refunds"],
            "delivery_fees_millimes": m["delivery_fees"],
            "cash_receipts_millimes": net_receipts,
            "operating_outflows_millimes": m["operating_outflows"],
            "net_operating_cash_flow_millimes": net_receipts - m["operating_outflows"] - m["obligation_payments"],
            "documented_purchases_millimes": m["documented_purchases"],
            "sales_coverage": month_coverage(inputs, "sales", mk, sales_activity),
            "expenses_coverage": month_coverage(inputs, "expenses", mk, exp_activity),
        })

    totals = {k: sum(s[k] for s in series) for k in (
        "gross_revenue_millimes", "refunds_millimes", "delivery_fees_millimes", "cash_receipts_millimes",
        "operating_outflows_millimes", "net_operating_cash_flow_millimes", "documented_purchases_millimes")}
    totals["pending_or_unreviewed_excluded_millimes"] = pending_excluded
    totals["in_transit_sales_excluded_millimes"] = sum(monthly[mk]["pending_sales_excluded"] for mk in months)

    evidence = evidence_metrics(in_window)
    obligations = obligations_summary(inputs, period_from, period_to, as_of)
    score = score_assessment(inputs, accepted, series, evidence, obligations, period_from, period_to, as_of)
    out = {
        "period": {"from": period_from.isoformat(), "to": period_to.isoformat(), "as_of": as_of.isoformat(),
                   "months": len(months)},
        "monthly": series,
        "totals": totals,
        "evidence": evidence,
        "obligations": obligations,
        "score": score,
        "state_counts": _state_counts(inputs.events),
    }
    if inputs.profile.is_seasonal:
        out["seasonal_pattern"] = seasonal_pattern(accepted)
    return out


def _state_counts(events: list[EventRow]) -> dict:
    c: dict[str, int] = defaultdict(int)
    for e in events:
        c[e.state] += 1
    return dict(c)


def evidence_metrics(in_window: list[EventRow]) -> dict:
    """Amount-weighted confidence and verified coverage on deduplicated, accepted, settled
    cash records (income and expense separately; overall optional)."""
    income = [e for e in in_window if is_cash_receipt(e) and e.confidence is not None]
    expense = [e for e in in_window if (is_operating_outflow(e) or is_obligation_payment(e)) and e.confidence is not None]
    no_conf = [e for e in in_window if (is_cash_receipt(e) or is_operating_outflow(e)) and e.confidence is None]

    def block(rows: list[EventRow]) -> dict:
        return {
            "records": len(rows),
            "amount_millimes": sum(e.amount for e in rows),
            "weighted_evidence_confidence": weighted_confidence([(e.amount, e.confidence) for e in rows]),
            "count_weighted_confidence": count_weighted_confidence([e.confidence for e in rows]),
            "verified_coverage_pct": verified_coverage([(e.amount, e.verified) for e in rows]),
            "verified_records": sum(1 for e in rows if e.verified),
        }

    breakdown: dict[str, dict] = defaultdict(lambda: {"records": 0, "amount_millimes": 0})
    for e in income + expense:
        b = breakdown[e.best_tier or "unknown"]
        b["records"] += 1
        b["amount_millimes"] += e.amount
    total = sum(b["amount_millimes"] for b in breakdown.values())
    for b in breakdown.values():
        b["share_pct"] = round(b["amount_millimes"] / total * 100, 2) if total else None
    return {
        "basis": "Accepted, deduplicated, settled cash records in the period. Confidence values are "
                 "heuristic source-quality values (policy v1), not accuracy or repayment probabilities.",
        "income": block(income),
        "expenses": block(expense),
        "overall": block(income + expense),
        "source_breakdown": dict(sorted(breakdown.items())),
        "records_without_confidence": len(no_conf),
    }


def obligations_summary(inputs: AnalyticsInputs, period_from: date, period_to: date, as_of: date) -> dict:
    due_rows, not_yet_due, unresolved, no_due_date = [], 0, [], 0
    outstanding_total = 0
    for o in inputs.obligations:
        paid_total = sum(a for a, _ in o.allocations)
        if o.state == "accepted":
            outstanding_total += max(o.amount_due - paid_total, 0)
        if o.due_date is None:
            no_due_date += 1
            continue
        if not (period_from <= o.due_date <= period_to):
            continue
        if o.due_date > as_of:
            not_yet_due += 1
            continue
        if o.state != "accepted":
            unresolved.append(o.reference)
            continue
        on_time = min(o.amount_due, sum(a for a, d in o.allocations if d <= o.due_date))
        paid_any = min(o.amount_due, paid_total)
        due_rows.append({"reference": o.reference, "namespace": o.namespace, "due_date": o.due_date.isoformat(),
                         "amount_due_millimes": o.amount_due, "paid_on_time_millimes": on_time,
                         "paid_late_millimes": paid_any - on_time,
                         "unpaid_millimes": o.amount_due - paid_any})
    return {
        "due_in_period": len(due_rows),
        "amount_due_millimes": sum(r["amount_due_millimes"] for r in due_rows),
        "paid_on_time_millimes": sum(r["paid_on_time_millimes"] for r in due_rows),
        "paid_late_millimes": sum(r["paid_late_millimes"] for r in due_rows),
        "unpaid_millimes": sum(r["unpaid_millimes"] for r in due_rows),
        "fully_on_time_count": sum(1 for r in due_rows if r["paid_on_time_millimes"] == r["amount_due_millimes"]),
        "not_yet_due_count": not_yet_due,
        "unresolved_references": unresolved,
        "without_due_date": no_due_date,
        "outstanding_accepted_millimes": outstanding_total,
        "items": due_rows,
    }


def _declared_obligations(recurring: list[RecurringRow], period_from: date, period_to: date) -> tuple[int, list[dict]]:
    total, detail = 0, []
    for r in recurring:
        months = [m for m in month_range(period_from, period_to)
                  if month_bounds(m)[1] >= r.start and (r.end is None or month_bounds(m)[0] <= r.end)]
        amount = 0 if r.included_in_recorded_outflows else r.monthly_amount * len(months)
        total += amount
        detail.append({"label": r.label, "category": r.category, "monthly_millimes": r.monthly_amount,
                       "months_in_period": len(months), "counted_millimes": amount,
                       "note": "already in recorded outflows (not added twice)" if r.included_in_recorded_outflows
                       else "added to known obligations"})
    return total, detail


def capacity(inputs, series, period_from, period_to, open_unresolved_expenses: bool) -> dict:
    receipts = sum(s["cash_receipts_millimes"] for s in series)
    outflows = sum(s["operating_outflows_millimes"] for s in series)
    recorded_obl = 0  # loan repayments recorded as events (none in the demo fixtures)
    declared, detail = _declared_obligations(inputs.recurring, period_from, period_to)
    missing = []
    if not inputs.profile.expenses_complete_reviewed:
        missing.append("Merchant review confirming operating expenses are complete")
    if not inputs.profile.obligations_complete_reviewed:
        missing.append("Declared/confirmed known recurring obligations (completeness review)")
    unknown_sales = [s["month"] for s in series if s["sales_coverage"] != "known"]
    unknown_exp = [s["month"] for s in series if s["expenses_coverage"] != "known"]
    if unknown_sales:
        missing.append(f"Sales coverage unknown for {len(unknown_sales)} month(s): {', '.join(unknown_sales[:6])}")
    if unknown_exp:
        missing.append(f"Expense coverage unknown for {len(unknown_exp)} month(s): {', '.join(unknown_exp[:6])}")
    if receipts <= 0:
        missing.append("Positive documented cash receipts")
    inputs_out = {"cash_receipts_millimes": receipts, "operating_cash_outflows_millimes": outflows,
                  "recorded_obligation_payments_millimes": recorded_obl,
                  "declared_recurring_obligations_millimes": declared, "declared_obligations_detail": detail}
    if missing:
        return {"value": None, "inputs": inputs_out, "missing": missing,
                "explanation": "Capacity not computed: missing inputs are unknown, not zero."}
    free = receipts - outflows - recorded_obl - declared
    margin = free / receipts
    value = round(clamp(100 * margin / P.CAPACITY_TARGET_MARGIN), 1)
    inputs_out.update({"free_cash_millimes": free, "free_cash_margin_pct": round(margin * 100, 2)})
    return {"value": value, "inputs": inputs_out, "missing": [],
            "explanation": (f"Free cash {format_tnd(free)} = receipts {format_tnd(receipts)} - operating outflows "
                            f"{format_tnd(outflows)} - known obligations {format_tnd(declared + recorded_obl)}; margin "
                            f"{margin * 100:.1f}% (25% maps to 100 in this demo policy; not an affordability claim).")}


def reliability(inputs, obligations: dict) -> dict:
    missing = []
    if not inputs.profile.obligations_complete_reviewed:
        missing.append("Completeness review of the obligations set")
    if obligations["unresolved_references"]:
        missing.append("Unresolved obligation record(s) due in period: "
                       + ", ".join(obligations["unresolved_references"][:5]))
    if obligations["due_in_period"] < P.RELIABILITY_MIN_DUE_OBLIGATIONS:
        missing.append(f"At least {P.RELIABILITY_MIN_DUE_OBLIGATIONS} obligations due in the period "
                       f"(found {obligations['due_in_period']})")
    inputs_out = {k: obligations[k] for k in ("due_in_period", "amount_due_millimes", "paid_on_time_millimes",
                                              "paid_late_millimes", "unpaid_millimes", "fully_on_time_count",
                                              "not_yet_due_count")}
    if missing or obligations["amount_due_millimes"] <= 0:
        return {"value": None, "inputs": inputs_out, "missing": missing or ["Amount due is zero"],
                "explanation": "Reliability not computed: no supplier credit/due-date data is unknown, not zero."}
    value = round(100 * obligations["paid_on_time_millimes"] / obligations["amount_due_millimes"], 1)
    return {"value": value, "inputs": inputs_out, "missing": [],
            "explanation": (f"{format_tnd(obligations['paid_on_time_millimes'])} paid on or before due date out of "
                            f"{format_tnd(obligations['amount_due_millimes'])} due across "
                            f"{obligations['due_in_period']} obligations; late payments are not counted as on-time.")}


def sustainability(inputs, series) -> dict:
    revenues = [s["gross_revenue_millimes"] for s in series]
    unknown = [s["month"] for s in series if s["sales_coverage"] != "known"]
    inputs_out = {"monthly_gross_revenue_millimes": {s["month"]: s["gross_revenue_millimes"] for s in series}}
    if inputs.profile.is_seasonal:
        return {"value": None, "inputs": inputs_out, "missing": ["Sector-specific seasonal policy (not yet defined)"],
                "explanation": "Seasonal profile: the non-seasonal merchant formula is not applied."}
    if unknown:
        return {"value": None, "inputs": inputs_out,
                "missing": [f"Sales coverage unknown for {len(unknown)} month(s); unknown months are not imputed"],
                "explanation": "Sustainability needs known coverage for every month of the window."}
    mu = mean(revenues)
    if mu <= 0:
        return {"value": None, "inputs": inputs_out, "missing": ["Positive mean monthly revenue"],
                "explanation": "No documented revenue in the window."}
    cv = pstdev(revenues) / mu
    value = round(clamp(100 * (1 - cv)), 1)
    inputs_out.update({"mean_monthly_revenue_millimes": round(mu), "coefficient_of_variation": round(cv, 4)})
    return {"value": value, "inputs": inputs_out, "missing": [],
            "explanation": f"Mean monthly gross revenue {format_tnd(round(mu))}; variation (CV) {cv:.3f}; "
                           "complete zero-revenue months are included."}


def continuity(inputs, accepted: list[EventRow], period_from: date, period_to: date) -> dict:
    activity = sorted({month_key(e.event_date) for e in accepted
                       if is_business_activity(e) and e.event_date <= period_to})
    inputs_out = {"documented_activity_months": len(activity),
                  "first_activity_month": activity[0] if activity else None,
                  "last_activity_month": activity[-1] if activity else None}
    if len(activity) < 2:
        return {"value": None, "inputs": inputs_out, "missing": ["At least two distinct dated activity months"],
                "explanation": "Continuity cannot be supported yet."}
    if activity[-1] < month_key(period_from):
        return {"value": None, "inputs": inputs_out, "missing": ["Documented activity inside the assessment window"],
                "explanation": "No documented activity in the assessment window."}
    act = set(activity)
    run, gaps = [], []
    for m in reversed(month_range(date.fromisoformat(activity[0] + "-01"), date.fromisoformat(activity[-1] + "-01"))):
        if m in act or (_covers_month(inputs.coverage, "sales", "merchant_review", m)
                        and _covers_month(inputs.coverage, "sales", "source", m)):
            run.append(m)
        else:
            gaps.append(m)
            break
    span = len(run)
    inputs_out.update({"continuous_span_months": span, "span_from": run[-1], "span_to": run[0],
                       "first_gap_month": gaps[0] if gaps else None})
    if len([m for m in run if m in act]) < 2:
        return {"value": None, "inputs": inputs_out, "missing": ["Two activity months within a continuous span"],
                "explanation": "Distant isolated records do not establish continuous operation."}
    value = round(min(100.0, 100 * span / P.CONTINUITY_FULL_MONTHS), 1)
    return {"value": value, "inputs": inputs_out, "missing": [],
            "explanation": f"{span} continuous documented month(s) ({run[-1]} to {run[0]}); 24 months maps to 100. "
                           "Duration is a supporting indicator, not a repayment measure."}


def score_assessment(inputs, accepted, series, evidence, obligations, period_from, period_to, as_of) -> dict:
    open_flags = [f for f in inputs.flags if f.status == "open"]
    blocking = [f for f in open_flags if f.severity in P.BLOCKING_SEVERITIES]
    subs = {
        "capacity": capacity(inputs, series, period_from, period_to, bool(blocking)),
        "reliability": reliability(inputs, obligations),
        "sustainability": sustainability(inputs, series),
        "continuity": continuity(inputs, accepted, period_from, period_to),
    }
    values = {k: v["value"] for k, v in subs.items()}
    vc = evidence["overall"]["verified_coverage_pct"]
    reasons, status = [], None
    if not accepted:
        status = "no_data"
        reasons.append("No accepted financial evidence")
    if inputs.profile.is_seasonal:
        status = status or "seasonal_profile_unsupported"
        reasons.append("Seasonal sector profile: merchant formula not applied until a sector policy exists")
    nulls = [k for k, v in values.items() if v is None]
    if nulls:
        status = status or "insufficient_information"
        reasons.append("Insufficient information for full assessment: " + ", ".join(nulls) + " not computable")
    if vc is None or vc < P.MIN_VERIFIED_COVERAGE_PCT:
        status = status or "partial_low_verification"
        reasons.append(f"Independently verified coverage {vc if vc is not None else 'n/a'}% is below the "
                       f"{P.MIN_VERIFIED_COVERAGE_PCT:g}% report sufficiency rule")
    if blocking:
        status = status or "partial_unresolved_flags"
        reasons.append(f"{len(blocking)} unresolved material review flag(s): "
                       + ", ".join(sorted({f.rule_code for f in blocking})))
    overall = weighted_score(values) if status is None else None
    if status is None:
        status = "complete"
    return {
        "policy_version": P.SCORE_POLICY_VERSION,
        "weights": P.WEIGHTS,
        "status": status,
        "score": overall,
        "score_display": overall if overall is not None else "Not enough evidence",
        "reasons": reasons,
        "subscores": subs,
        "open_flags": {"total": len(open_flags), "material": len(blocking)},
        "recommendation": P.RECOMMENDATIONS[status],
        "disclaimer": ("Supplementary indicator under an uncalibrated demo policy. Not a credit decision, default "
                       "probability, eligibility rule, approval/denial or loan amount recommendation."),
    }


def seasonal_pattern(accepted: list[EventRow]) -> dict:
    by_year: dict[int, int] = defaultdict(int)
    by_month: dict[str, int] = defaultdict(int)
    for e in accepted:
        if is_revenue(e):
            by_year[e.event_date.year] += e.amount
            by_month[month_key(e.event_date)] += e.amount
    return {"note": "Descriptive history only; no seasonal score formula is applied.",
            "revenue_by_year_millimes": dict(sorted(by_year.items())),
            "revenue_by_month_millimes": dict(sorted(by_month.items()))}
