"""Unit tests for deterministic analytics and the complementary score (policy v1)."""

from dataclasses import replace
from datetime import date

from app.services.analytics.engine import (
    AnalyticsInputs,
    CoverageRow,
    EventRow,
    FlagRow,
    ObligationRow,
    ProfileRow,
    RecurringRow,
    compute,
    obligations_summary,
    weighted_score,
)

PF, PT, AS_OF = date(2025, 12, 1), date(2026, 11, 30), date(2026, 12, 1)
MONTHS = [date(2025, 12, 15)] + [date(2026, m, 15) for m in range(1, 12)]


def test_readme_weighted_score_example_is_82():
    assert weighted_score({"capacity": 80, "reliability": 92, "sustainability": 75, "continuity": 80}) == 82.0


def test_any_null_subscore_gives_null_overall_without_renormalizing():
    assert weighted_score({"capacity": 80, "reliability": None, "sustainability": 75, "continuity": 80}) is None


def _events(revenue_by_month: list[int], conf: int = 95, verified: bool = True) -> list[EventRow]:
    out, i = [], 0
    for d, rev in zip(MONTHS, revenue_by_month, strict=True):
        i += 1
        if rev:
            out.append(EventRow(i * 10 + 1, "sale", "cod_sale", "noncash", rev, d, "delivered", "accepted", conf,
                                verified, "PARTNER_AUTHENTICATED"))
            out.append(EventRow(i * 10 + 2, "payment", "cod_settlement", "in", rev, d, "settled", "accepted", conf,
                                verified, "PARTNER_AUTHENTICATED"))
        out.append(EventRow(i * 10 + 3, "payment", "supplier_payment", "out", 600_000, d, "settled", "accepted",
                            conf, verified, "PARTNER_AUTHENTICATED"))
    # Activity a year earlier for continuity.
    out.append(EventRow(9001, "sale", "cod_sale", "noncash", 1_000_000, date(2024, 12, 10), "delivered", "accepted",
                        conf, verified))
    return out


def _coverage(source=True) -> list[CoverageRow]:
    rows = [CoverageRow(s, "merchant_review", date(2024, 12, 1), PT, "complete") for s in ("sales", "expenses")]
    if source:
        rows += [CoverageRow(s, "source", date(2024, 12, 1), PT, "complete") for s in ("sales", "expenses")]
    return rows


def _obligations(n=4, on_time=True) -> list[ObligationRow]:
    out = []
    for k in range(n):
        due = date(2026, 3 + k, 10)
        paid = due if on_time else date(2026, 3 + k, 25)
        out.append(ObligationRow(k, f"INV-{k}", "sup", due, 600_000, "accepted", ((600_000, paid),)))
    return out


def _inputs(**kw) -> AnalyticsInputs:
    base = dict(
        profile=ProfileRow("online_merchant", False, True, True),
        events=_events([1_000_000] * 12),
        obligations=_obligations(),
        recurring=[RecurringRow("rent", "rent", 100_000, date(2024, 1, 1), None, False)],
        coverage=_coverage(),
        flags=[],
    )
    base.update(kw)
    return AnalyticsInputs(**base)


def test_complete_inputs_give_full_score_and_formulas():
    out = compute(_inputs(), PF, PT, AS_OF)
    s = out["score"]
    assert s["status"] == "complete"
    # Capacity: receipts 12.0M, outflows 7.2M, declared 1.2M -> free 3.6M, margin 30% -> 120 -> clamp 100.
    assert s["subscores"]["capacity"]["inputs"]["free_cash_millimes"] == 3_600_000
    assert s["subscores"]["capacity"]["value"] == 100.0
    assert s["subscores"]["reliability"]["value"] == 100.0
    assert s["subscores"]["sustainability"]["value"] == 100.0  # constant revenue -> cv 0
    # Coverage (merchant review + source) from Dec-2024 makes the zero months covered: 24-month span.
    assert s["subscores"]["continuity"]["value"] == 100.0
    assert s["score"] == weighted_score({k: v["value"] for k, v in s["subscores"].items()})


def test_continuity_isolated_distant_record_does_not_extend_span():
    cov = [CoverageRow(sc, lvl, PF, PT, "complete") for sc in ("sales", "expenses")
           for lvl in ("merchant_review", "source")]
    c = compute(_inputs(coverage=cov), PF, PT, AS_OF)["score"]["subscores"]["continuity"]
    assert c["inputs"]["continuous_span_months"] == 12 and c["value"] == 50.0
    assert c["inputs"]["first_gap_month"] == "2025-11"


def test_capacity_margin_mapping_and_negative_documented_cash():
    out = compute(_inputs(recurring=[RecurringRow("loan", "loan_installment", 250_000, date(2024, 1, 1), None,
                                                  False)]), PF, PT, AS_OF)
    cap = out["score"]["subscores"]["capacity"]
    # free = 12.0M - 7.2M - 3.0M = 1.8M -> 15% margin -> 60
    assert cap["inputs"]["free_cash_millimes"] == 1_800_000 and cap["value"] == 60.0
    neg = compute(_inputs(recurring=[RecurringRow("loan", "loan_installment", 900_000, date(2024, 1, 1), None,
                                                  False)]), PF, PT, AS_OF)
    assert neg["score"]["subscores"]["capacity"]["value"] == 0.0


def test_obligation_already_in_outflows_not_counted_twice():
    out = compute(_inputs(recurring=[RecurringRow("rent", "rent", 100_000, date(2024, 1, 1), None, True)]),
                  PF, PT, AS_OF)
    assert out["score"]["subscores"]["capacity"]["inputs"]["declared_recurring_obligations_millimes"] == 0


def test_missing_expense_review_makes_capacity_null_not_zero():
    out = compute(_inputs(profile=ProfileRow("online_merchant", False, False, True)), PF, PT, AS_OF)
    assert out["score"]["subscores"]["capacity"]["value"] is None
    assert out["score"]["score"] is None and out["score"]["status"] == "insufficient_information"


def test_reliability_partial_late_and_minimum_count():
    obs = [
        ObligationRow(1, "A", "s", date(2026, 3, 10), 300_000, "accepted", ((200_000, date(2026, 3, 1)),)),  # 100 due
        ObligationRow(2, "B", "s", date(2026, 4, 10), 300_000, "accepted",
                      ((150_000, date(2026, 4, 1)), (150_000, date(2026, 4, 20)))),  # half late
        ObligationRow(3, "C", "s", date(2026, 5, 10), 300_000, "accepted", ((300_000, date(2026, 5, 9)),)),
        ObligationRow(4, "D", "s", date(2026, 12, 20), 300_000, "accepted", ()),  # not yet due (outside window)
    ]
    summary = obligations_summary(_inputs(obligations=obs), PF, PT, AS_OF)
    assert summary["due_in_period"] == 3
    assert summary["paid_on_time_millimes"] == 200_000 + 150_000 + 300_000
    assert summary["paid_late_millimes"] == 150_000 and summary["unpaid_millimes"] == 100_000
    r = compute(_inputs(obligations=obs), PF, PT, AS_OF)["score"]["subscores"]["reliability"]
    assert r["value"] == round(100 * 650_000 / 900_000, 1)
    few = compute(_inputs(obligations=obs[:2]), PF, PT, AS_OF)["score"]["subscores"]["reliability"]
    assert few["value"] is None  # fewer than 3 due obligations -> null, not zero


def test_unresolved_obligation_in_window_makes_reliability_null():
    obs = _obligations()
    obs[0] = replace(obs[0], state="quarantined")
    r = compute(_inputs(obligations=obs), PF, PT, AS_OF)["score"]["subscores"]["reliability"]
    assert r["value"] is None and any("Unresolved" in m for m in r["missing"])


def test_complete_zero_month_distinct_from_unknown_month():
    revenue = [1_000_000] * 12
    revenue[5] = 0
    # With source-level coverage the empty month is a known zero -> S computed and includes the zero.
    known = compute(_inputs(events=_events(revenue)), PF, PT, AS_OF)
    assert known["monthly"][5]["sales_coverage"] == "known"
    assert known["score"]["subscores"]["sustainability"]["value"] is not None
    assert known["score"]["subscores"]["sustainability"]["value"] < 100
    # Without source-level coverage, the empty month is unknown -> S null (not imputed).
    unknown = compute(_inputs(events=_events(revenue), coverage=_coverage(source=False)), PF, PT, AS_OF)
    assert unknown["monthly"][5]["sales_coverage"] == "unknown"
    assert unknown["score"]["subscores"]["sustainability"]["value"] is None


def test_sustainability_cv_formula():
    revenue = [500_000, 1_500_000] * 6  # mean 1.0M, pstdev 0.5M -> cv 0.5 -> 50
    out = compute(_inputs(events=_events(revenue)), PF, PT, AS_OF)
    assert out["score"]["subscores"]["sustainability"]["value"] == 50.0


def test_confidence_does_not_change_financial_subscores_only_sufficiency():
    high = compute(_inputs(events=_events([1_000_000] * 12, conf=95, verified=True)), PF, PT, AS_OF)["score"]
    low = compute(_inputs(events=_events([1_000_000] * 12, conf=30, verified=False)), PF, PT, AS_OF)["score"]
    assert {k: v["value"] for k, v in high["subscores"].items()} == {k: v["value"] for k, v in low["subscores"].items()}
    assert high["status"] == "complete" and high["score"] is not None
    assert low["status"] == "partial_low_verification" and low["score"] is None


def test_seasonal_profile_has_no_score_but_descriptive_pattern():
    out = compute(_inputs(profile=ProfileRow("farmer", True, True, True)), PF, PT, AS_OF)
    assert out["score"]["status"] == "seasonal_profile_unsupported" and out["score"]["score"] is None
    assert "seasonal_pattern" in out


def test_material_open_flag_withholds_score_and_empty_is_no_data():
    out = compute(_inputs(flags=[FlagRow(1, "CONFLICTING_AMOUNTS", "high", "open")]), PF, PT, AS_OF)
    assert out["score"]["status"] == "partial_unresolved_flags" and out["score"]["score"] is None
    empty = compute(_inputs(events=[], obligations=[]), PF, PT, AS_OF)
    assert empty["score"]["status"] == "no_data" and empty["score"]["score"] is None
    assert empty["score"]["score_display"] == "Not enough evidence"


def test_pending_and_transfers_not_counted_as_cash_or_revenue():
    evs = _events([1_000_000] * 12) + [
        EventRow(7001, "sale", "app_sale", "in", 999_000, date(2026, 6, 1), "pending", "pending_review", None, False),
        EventRow(7002, "transfer", "own_account_transfer", "in", 5_000_000, date(2026, 6, 2), "settled", "accepted",
                 100, True),
    ]
    base = compute(_inputs(), PF, PT, AS_OF)["totals"]
    out = compute(_inputs(events=evs), PF, PT, AS_OF)["totals"]
    assert out["cash_receipts_millimes"] == base["cash_receipts_millimes"]
    assert out["gross_revenue_millimes"] == base["gross_revenue_millimes"]
