"""Individual Financial Progress summary: an allowlisted, plain-language projection of the
unchanged Phase 1 analytics.

Data minimization is enforced by the response schema itself (`extra="forbid"`, at most three
indicators, one next step): no score, confidence percentage, subscore, weight, ratio, rule code
or chart series can leave this endpoint. Missing data is described as missing, never as poor
performance. The detailed report stays available to the owner through the deliberate
secondary flow (/analytics, /assessments) and to authorized analysts through /analyst."""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import ImportBatch, ReviewFlag
from app.services.analytics.loader import analytics_for
from app.services.ingestion.importer import default_window

Level = Literal["not_started", "growing", "good"]
StatusCode = Literal["getting_started", "building", "more_evidence_needed", "needs_attention", "history_saved",
                     "ready"]


class Indicator(BaseModel):
    model_config = ConfigDict(extra="forbid")
    key: Literal["history_months", "accepted_records", "status"]
    label: str
    value_text: str
    level: Level


class NextStep(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["upload_record", "check_upload", "review_records", "declare_coverage", "add_proof",
                    "share_when_ready", "keep_going"]
    title: str
    detail: str
    href: str


class ProgressSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: StatusCode
    headline: str
    explanation: str
    indicators: list[Indicator] = Field(max_length=3)
    next_step: NextStep
    notices: list[str] = Field(default_factory=list, max_length=2)
    detailed_report_href: str = "/merchant/report"
    disclaimer: str


STATUS_TEXT: dict[str, tuple[StatusCode, str, str]] = {
    "no_data": ("getting_started", "Getting started",
                "Add your first records so your financial history can start."),
    "insufficient_information": ("building", "Building your financial history",
                                 "You are on your way. A few more months or records will complete the picture."),
    "partial_low_verification": ("more_evidence_needed", "More evidence needed",
                                 "Your history is growing. Records with proof, such as partner statements, help most."),
    "partial_unresolved_flags": ("needs_attention", "A few records need your check",
                                 "Some records need a quick check before they count."),
    "seasonal_profile_unsupported": ("history_saved", "Your history is saved",
                                     "A seasonal assessment is not available yet; your records are kept safely."),
    "complete": ("ready", "Your financial history is ready",
                 "You can share it with a partner if and when you choose."),
}

DISCLAIMER = ("This is a simple view of your recorded history. It is not a loan decision. Points, missions and "
              "rewards never change your financial assessment. Simulated data in this demo.")


def _history_level(months: int, window: int) -> Level:
    if months == 0:
        return "not_started"
    return "good" if months >= max(window - 1, 1) else "growing"


def build(db: Session, merchant_id: int, as_of: date) -> ProgressSummary:
    df, dt = default_window(as_of)
    a = analytics_for(db, merchant_id, df, dt, as_of)
    score = a["score"]
    code, headline, explanation = STATUS_TEXT[score["status"]]
    window = int(a["period"]["months"])
    months = sum(1 for m in a["monthly"] if m["gross_revenue_millimes"] or m["cash_receipts_millimes"]
                 or m["operating_outflows_millimes"] or m["documented_purchases_millimes"])
    accepted = int(a["state_counts"].get("accepted", 0))
    # The user's own correction requests wait for a reviewer, not for the user (D40).
    open_flags = db.scalar(select(func.count(ReviewFlag.id)).where(
        ReviewFlag.merchant_id == merchant_id, ReviewFlag.status == "open",
        ReviewFlag.rule_code != "MERCHANT_CORRECTION_REQUEST")) or 0
    unconfirmed = db.scalar(select(func.count(ImportBatch.id)).where(ImportBatch.merchant_id == merchant_id,
                                                                    ImportBatch.status == "parsed")) or 0
    unknown_months = sum(1 for m in a["monthly"] if m["sales_coverage"] != "known")

    indicators = [
        Indicator(key="history_months", label="Months of history",
                  value_text=f"{months} of the last {window} months have records",
                  level=_history_level(months, window)),
        Indicator(key="accepted_records", label="Records accepted",
                  value_text=f"{accepted} record{'s' if accepted != 1 else ''} accepted",
                  level="not_started" if accepted == 0 else ("good" if accepted >= 20 else "growing")),
        Indicator(key="status", label="Status", value_text=headline,
                  level="good" if code == "ready" else ("not_started" if code == "getting_started" else "growing")),
    ]

    if unconfirmed:
        step = NextStep(action="check_upload", title="Check the amounts we read",
                        detail="An upload is waiting for you to confirm the amounts.", href="/merchant/records/review")
    elif open_flags:
        step = NextStep(action="review_records", title="Check a few records",
                        detail=f"{open_flags} record{'s' if open_flags != 1 else ''} need a quick check.",
                        href="/merchant/reviews")
    elif score["status"] == "no_data":
        step = NextStep(action="upload_record", title="Add your first record",
                        detail="Upload a receipt, an invoice or a partner statement.", href="/merchant/records/add")
    elif unknown_months:
        step = NextStep(action="declare_coverage", title="Tell us about missing months",
                        detail="Say which months your records fully cover, or add income for missing months.",
                        href="/merchant/sources")
    elif score["status"] == "partial_low_verification":
        step = NextStep(action="add_proof", title="Add records with proof",
                        detail="Statements from delivery or supplier partners count more than notes.",
                        href="/merchant/records/add")
    elif score["status"] == "complete":
        step = NextStep(action="share_when_ready", title="Share only if you want to",
                        detail="Approve a partner's request or start a share yourself. You can stop it any time.",
                        href="/merchant/progress")
    else:
        step = NextStep(action="keep_going", title="Keep using Inclusion",
                        detail="Payments you make and receive here are added to your history automatically.",
                        href="/merchant/pay")

    notices: list[str] = []
    if open_flags:
        notices.append("Some records are waiting for your check. They do not count until checked.")
    if a["totals"].get("pending_or_unreviewed_excluded_millimes"):
        notices.append("Some amounts are still under review and are not counted yet.")
    return ProgressSummary(status=code, headline=headline, explanation=explanation, indicators=indicators,
                           next_step=step, notices=notices[:2], disclaimer=DISCLAIMER)
