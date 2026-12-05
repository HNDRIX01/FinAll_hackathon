"""Pure mission rule evaluation (no DB, no LLM): known enum rules only, no rules DSL.

Eligibility filters settled candidate events; progress is always recomputed from the full
set of candidates of an enrollment, so retries, refunds and same-day splits are handled
deterministically. Minimum spend is a filter, never a recommendation to spend."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

EVENT_RULES = {"first_merchant_purchase", "distinct_day_purchases", "everyday_purchases", "first_customer_receipt"}
PAYER_RULES = {"first_merchant_purchase", "distinct_day_purchases", "everyday_purchases"}


@dataclass(frozen=True)
class Candidate:
    transfer_id: int
    day: date
    counterparty_id: int
    amount: int
    eligible: bool
    reversed: bool


def eligibility(rule: str, params: dict, *, perspective: str, kind: str, classification: str,
                counterparty_category: str, counterparty_kind: str, amount: int) -> tuple[bool, str]:
    """Return (eligible, reason). Only settled `payment` transfers can ever be eligible: reward
    payouts, demo funding, savings movements, reversals and recoveries never are (no recursion)."""
    if rule not in EVENT_RULES:
        return False, "rule_not_event_driven"
    if kind != "payment":
        return False, "not_an_eligible_payment"
    minimum = int(params.get("min_amount_millimes", 1))
    if rule in PAYER_RULES:
        if perspective != "sender":
            return False, "not_the_payer"
        if counterparty_kind != "directory" or counterparty_category not in params.get("categories", []):
            return False, "recipient_category_not_eligible"
        if amount < minimum:
            return False, "below_minimum_amount"
        return True, "eligible"
    # first_customer_receipt
    if perspective != "recipient":
        return False, "not_the_recipient"
    if classification != "customer_sale":
        return False, "not_a_customer_sale"
    if amount < minimum:
        return False, "below_minimum_amount"
    return True, "eligible"


def progress(rule: str, params: dict, candidates: list[Candidate]) -> dict:
    """Progress from current candidates. Same-day splits count once (per day for grocery,
    per shop and day for everyday purchases); reversed candidates never count."""
    live = sorted((c for c in candidates if c.eligible and not c.reversed), key=lambda c: (c.day, c.transfer_id))
    counted: list[int] = []
    if rule in ("first_merchant_purchase", "first_customer_receipt"):
        counted = [live[0].transfer_id] if live else []
        return {"count": len(counted), "target": 1, "complete": bool(counted), "counted_transfer_ids": counted,
                "distinct_days": len({c.day for c in live[:1]})}
    if rule == "distinct_day_purchases":
        seen: set[date] = set()
        for c in live:
            if c.day not in seen:
                seen.add(c.day)
                counted.append(c.transfer_id)
        target = int(params["target_days"])
        return {"count": len(seen), "target": target, "complete": len(seen) >= target,
                "counted_transfer_ids": counted, "distinct_days": len(seen)}
    if rule == "everyday_purchases":
        pairs: set[tuple[date, int]] = set()
        for c in live:
            key = (c.day, c.counterparty_id)
            if key not in pairs:
                pairs.add(key)
                counted.append(c.transfer_id)
        days = len({d for d, _ in pairs})
        target, min_days = int(params["target_count"]), int(params["min_distinct_days"])
        return {"count": len(pairs), "target": target, "complete": len(pairs) >= target and days >= min_days,
                "counted_transfer_ids": counted, "distinct_days": days, "min_distinct_days": min_days}
    return {"count": 0, "target": 1, "complete": False, "counted_transfer_ids": [], "distinct_days": 0}


def still_eligible_after_refund(params: dict, remaining_amount: int) -> bool:
    return remaining_amount >= max(int(params.get("min_amount_millimes", 1)), 1)
