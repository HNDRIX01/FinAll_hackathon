"""Deterministic review flags (anomalies). Flags are review signals, not fraud findings."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ReviewFlag

RULES: dict[str, dict] = {
    "DUPLICATE_DOCUMENT": {"severity": "low", "title": "Same file uploaded again"},
    "DUPLICATE_EXTERNAL_REFERENCE": {"severity": "medium", "title": "Reference repeated within an import"},
    "INVALID_DATE": {"severity": "medium", "title": "Invalid or future date"},
    "LINE_SUM_MISMATCH": {"severity": "medium", "title": "Document lines do not add up to stated total"},
    "SUSPICIOUS_REUSED_INVOICE_ID": {"severity": "high", "title": "Invoice identifier reused with different values"},
    "INCONSISTENT_MERCHANT_IDENTITY": {"severity": "high", "title": "Merchant reference does not match account"},
    "COD_SETTLEMENT_MISMATCH": {"severity": "medium", "title": "COD payout does not match parcels minus fees"},
    "IMPOSSIBLE_STATUS_TRANSITION": {"severity": "medium", "title": "Status change not allowed"},
    "REVENUE_SPIKE": {"severity": "low", "title": "Monthly revenue far above available baseline"},
    "SPLIT_NATIVE_TRANSACTIONS": {"severity": "low", "title": "Several small app payments from one counterparty in a day"},
    "CONFLICTING_AMOUNTS": {"severity": "high", "title": "Sources disagree on amount/date"},
    "OVER_ALLOCATED_OBLIGATION": {"severity": "medium", "title": "Payments exceed invoice amount"},
    "MERCHANT_CORRECTION_REQUEST": {"severity": "low", "title": "Correction requested by the user"},
}
BLOCKING_SEVERITIES = {"high", "blocking"}


def raise_flag(
    db: Session,
    *,
    merchant_id: int,
    rule_code: str,
    explanation: str,
    dedup_key: str,
    details: dict | None = None,
    event_ids: list[int] | None = None,
    evidence_ids: list[int] | None = None,
    batch_id: int | None = None,
    severity: str | None = None,
) -> ReviewFlag:
    """Create a flag once per (merchant, dedup_key). Re-raising returns the existing one,
    so repeated imports never multiply flags or penalties."""
    existing = db.scalar(
        select(ReviewFlag).where(ReviewFlag.merchant_id == merchant_id, ReviewFlag.dedup_key == dedup_key)
    )
    if existing:
        return existing
    flag = ReviewFlag(
        merchant_id=merchant_id,
        rule_code=rule_code,
        severity=severity or RULES[rule_code]["severity"],
        explanation=explanation,
        details=details or {},
        event_ids=event_ids or [],
        evidence_ids=evidence_ids or [],
        batch_id=batch_id,
        dedup_key=dedup_key[:200],
    )
    db.add(flag)
    db.flush()
    return flag
