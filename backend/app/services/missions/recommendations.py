"""Personalized mission recommendations (PHASE_2.md section 7).

AI only *suggests*: the input is a minimal synthetic aggregate (sector, cash-flow band, history
months, savings state, mission state) with no raw invoices, customer data or secrets. Every
suggestion is validated server-side (mission must exist and be open to this user, amounts within
safe limits, affordability check forced when cash flow is unknown); anything invalid is dropped
and the deterministic recommender is used when the provider is off, missing a key or failing.
Recommendations never determine reward eligibility, budgets, transactions or the score."""

from __future__ import annotations

import json
import logging
from collections.abc import Callable
from datetime import date

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import LessonCompletion, Merchant, MissionTemplate, SavingsGoal, User, UserMission
from app.services.analytics.loader import analytics_for
from app.services.ingestion.importer import default_window
from app.services.missions.catalog import LESSONS

log = logging.getLogger(__name__)

MIN_SUGGESTED, MAX_SUGGESTED = 1_000, 100_000  # 1..100 DT a month; the user always chooses
BAND_CAP = {"unknown": 10_000, "low": 10_000, "medium": 20_000, "high": 50_000}


class MissionRecommendation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    template_code: str = Field(min_length=3, max_length=40)
    reason: str = Field(min_length=5, max_length=240)
    suggested_amount_millimes: int | None = None
    duration_months: int | None = Field(None, ge=1, le=24)
    priority: int = Field(2, ge=1, le=3)
    affordability_check_required: bool = True
    uncertainty: str | None = Field(None, max_length=200)


class RecommendationSet(BaseModel):
    model_config = ConfigDict(extra="forbid")
    recommendations: list[MissionRecommendation] = Field(max_length=5)


def build_context(db: Session, user: User, as_of: date) -> dict:
    """Minimal aggregates only (bands and counts), never amounts per counterparty or documents."""
    m = db.get(Merchant, user.merchant_id)
    df, dt = default_window(as_of)
    a = analytics_for(db, user.merchant_id, df, dt, as_of)
    known = [x for x in a["monthly"] if x["sales_coverage"] == "known" and x["cash_receipts_millimes"] > 0]
    avg_net = (sum(x["net_operating_cash_flow_millimes"] for x in known) // len(known)) if known else None
    if avg_net is None or len(known) < 3:
        band = "unknown"
    elif avg_net < 300_000:
        band = "low"
    elif avg_net < 1_500_000:
        band = "medium"
    else:
        band = "high"
    ums = db.execute(select(UserMission, MissionTemplate).join(MissionTemplate,
                                                               MissionTemplate.id == UserMission.template_id)
                     .where(UserMission.user_id == user.id)).all()
    state: dict[str, str] = {}
    for um, tpl in ums:
        state[tpl.code] = um.status if tpl.code not in state or um.status in ("enrolled", "in_progress") \
            else state[tpl.code]
    goals = db.scalars(select(SavingsGoal).where(SavingsGoal.user_id == user.id,
                                                 SavingsGoal.status.in_(("active", "paused")))).all()
    lessons_done = set(db.scalars(select(LessonCompletion.lesson_code)
                                  .where(LessonCompletion.user_id == user.id)).all())
    return {"sector": m.sector, "cash_flow_band": band, "history_months_known": len(known),
            "has_active_savings_goal": bool(goals), "mission_state": state,
            "lessons_remaining": [x["code"] for x in LESSONS if x["code"] not in lessons_done],
            "is_business_account": True}


def deterministic(ctx: dict) -> list[MissionRecommendation]:
    st = ctx["mission_state"]
    cap = BAND_CAP[ctx["cash_flow_band"]]
    unknown = ctx["cash_flow_band"] == "unknown"
    out: list[MissionRecommendation] = []
    if st.get("FIRST_PAYMENT") in (None, "enrolled"):
        out.append(MissionRecommendation(
            template_code="FIRST_PAYMENT", priority=1, affordability_check_required=False,
            reason="Pay digitally for something you already buy, such as groceries. No extra spending needed."))
    if not ctx["has_active_savings_goal"]:
        out.append(MissionRecommendation(
            template_code="SAVINGS_JOURNEY", priority=1 if not unknown else 2, suggested_amount_millimes=cap,
            duration_months=6 if unknown else 12, affordability_check_required=True,
            reason=("Start small: choose an amount you can keep every month. You can withdraw any time."),
            uncertainty="Your income history is short, so pick a flexible amount." if unknown else None))
    if st.get("GROCERY_HABIT") not in ("enrolled", "in_progress"):
        out.append(MissionRecommendation(
            template_code="GROCERY_HABIT", priority=2, affordability_check_required=False,
            reason="Use digital payments for groceries you already buy on different days."))
    if ctx["lessons_remaining"]:
        out.append(MissionRecommendation(
            template_code="FINANCIAL_LITERACY", priority=3, affordability_check_required=False,
            reason="A 3-minute lesson on budgeting, saving or payment safety. Points only."))
    if ctx["is_business_account"] and st.get("FIRST_MERCHANT_RECEIPT") in (None, "enrolled"):
        out.append(MissionRecommendation(
            template_code="FIRST_MERCHANT_RECEIPT", priority=3, affordability_check_required=False,
            reason="Ask a registered customer to pay you digitally with a sale reference."))
    return sorted(out, key=lambda r: r.priority)[:3]


def validate(recs: list[MissionRecommendation], ctx: dict, allowed_codes: set[str]) -> list[MissionRecommendation]:
    cap = BAND_CAP[ctx["cash_flow_band"]]
    seen: set[str] = set()
    ok: list[MissionRecommendation] = []
    for r in recs:
        if r.template_code not in allowed_codes or r.template_code in seen:
            continue  # hallucinated or duplicate mission: dropped
        if r.suggested_amount_millimes is not None:
            if not MIN_SUGGESTED <= r.suggested_amount_millimes <= MAX_SUGGESTED:
                continue
            r.suggested_amount_millimes = min(r.suggested_amount_millimes, cap)
        if ctx["cash_flow_band"] == "unknown" and r.template_code in ("SAVINGS_JOURNEY", "MATCHED_SAVINGS"):
            r.affordability_check_required = True
        seen.add(r.template_code)
        ok.append(r)
    return sorted(ok, key=lambda r: r.priority)[:3]


PROMPT = ("You suggest at most three simulated financial-inclusion missions for a user in Tunisia with limited "
          "financial literacy. Use only template codes from AVAILABLE. Never pressure the user to spend or save "
          "more than they can afford; minimum spend is a filter, not a goal. If cash flow is unknown, suggest low "
          "or no-cost goals and set affordability_check_required=true. Plain, encouraging language, max 30 words "
          "per reason. Return JSON matching the schema.")


def _gemini_call(ctx: dict, available: list[dict]) -> list[MissionRecommendation]:
    s = get_settings()
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=s.gemini_api_key,
                          http_options=types.HttpOptions(timeout=s.gemini_timeout_seconds * 1000))
    schema = RecommendationSet.model_json_schema()
    resp = client.models.generate_content(
        model=s.gemini_model,
        contents=[json.dumps({"USER": ctx, "AVAILABLE": available})],
        config=types.GenerateContentConfig(system_instruction=PROMPT, response_mime_type="application/json",
                                           response_json_schema=_strip(schema), temperature=0.2))
    return RecommendationSet.model_validate_json(resp.text or "").recommendations


def _strip(node):
    drop = {"maxLength", "minLength", "maximum", "minimum", "maxItems", "title", "default"}
    if isinstance(node, dict):
        return {k: _strip(v) for k, v in node.items() if k not in drop}
    if isinstance(node, list):
        return [_strip(v) for v in node]
    return node


def recommend(db: Session, user: User, as_of: date,
              llm: Callable[[dict, list[dict]], list[MissionRecommendation]] | None = None) -> dict:
    ctx = build_context(db, user, as_of)
    templates = db.scalars(select(MissionTemplate).where(MissionTemplate.status == "active")).all()
    allowed = {t.code for t in templates}
    available = [{"code": t.code, "title": t.title, "category": t.category} for t in templates]
    s = get_settings()
    source, note = "deterministic", None
    recs: list[MissionRecommendation] = []
    use_llm = llm is not None or (s.recommendation_provider == "gemini" and bool(s.gemini_api_key))
    if use_llm:
        try:
            recs = validate((llm or _gemini_call)(ctx, available), ctx, allowed)
            source = "ai_validated"
        except (ValidationError, ValueError) as exc:
            note = f"AI output rejected by validation ({type(exc).__name__})"
        except Exception as exc:  # noqa: BLE001 - network/SDK errors fall back silently
            log.warning("Recommendation provider failed: %s", type(exc).__name__)
            note = "AI provider unavailable"
        if not recs:
            source = "deterministic_fallback"
    if not recs:
        recs = deterministic(ctx)
    titles = {t.code: t.title for t in templates}
    return {"source": source, "note": note,
            "recommendations": [{**r.model_dump(), "title": titles.get(r.template_code, r.template_code)}
                                for r in recs],
            "policy": "Suggestions only. You choose. Missions never change your financial assessment."}
