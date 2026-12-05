"""Complementary financial scoring policy v1 (README section 10) — DEMO configuration.

Weights, caps and thresholds are provisional and uncalibrated. This is supplementary
support for an institution, not a default probability, eligibility rule or decision."""

SCORE_POLICY_VERSION = "complementary-score-policy-v1-demo"

WEIGHTS = {"capacity": 0.35, "reliability": 0.25, "sustainability": 0.20, "continuity": 0.20}
CAPACITY_TARGET_MARGIN = 0.25  # 25% free-cash margin maps to 100 in this demo only
RELIABILITY_MIN_DUE_OBLIGATIONS = 3
CONTINUITY_FULL_MONTHS = 24
WINDOW_MONTHS = 12
# Report sufficiency rule (not a borrower eligibility threshold).
MIN_VERIFIED_COVERAGE_PCT = 50.0
BLOCKING_SEVERITIES = {"high", "blocking"}

# Economic classification used by the cash and accrual views.
REVENUE_SALE_CATEGORIES = {"cod_sale", "app_sale", "cash_sale"}
REVENUE_SALE_STATUSES = {"delivered", "settled"}
REVENUE_REDUCTION_CATEGORIES = {"customer_refund", "app_refund"}
OPERATING_RECEIPT_CATEGORIES = {"cod_settlement", "app_sale", "cash_sale"}
RECEIPT_REDUCTION_CATEGORIES = {"app_refund"}
OPERATING_OUTFLOW_CATEGORIES = {"supplier_payment", "operating_expense", "delivery_net_charge"}
OBLIGATION_PAYMENT_CATEGORIES = {"loan_repayment"}
NON_OPERATING_CATEGORIES = {"own_account_transfer", "financing_proceeds", "cashback"}

RECOMMENDATIONS = {
    "complete": "Documented commercial activity is available for institutional review. "
                "Confirm outstanding obligations and affordability.",
    "insufficient_information": "Insufficient information for full assessment. Request the missing "
                                "information listed below before relying on these indicators.",
    "partial_low_verification": "Indicators rely mostly on evidence that is not independently verified. "
                                "Request additional verified sources or institutional verification.",
    "partial_unresolved_flags": "Potential concerns require clarification: unresolved material review flags "
                                "are listed below.",
    "seasonal_profile_unsupported": "Seasonal activity: the non-seasonal score is not applied. Review the "
                                    "descriptive yearly pattern and request sector-appropriate evidence.",
    "no_data": "No accepted financial evidence yet. The score is unavailable (not zero).",
}
