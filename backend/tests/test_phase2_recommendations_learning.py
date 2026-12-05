"""PHASE_2.md acceptance 6: AI recommendation validation and deterministic fallback; quiz reward once;
points/lessons never mutate the financial assessment."""

from __future__ import annotations

from datetime import date

from conftest import MERCHANT_A, Api, SessionLocal
from sqlalchemy import select

from app.models import User
from app.services.missions import recommendations as R
from app.services.missions.catalog import LESSONS


def _user(db) -> User:
    return db.scalar(select(User).where(User.email == MERCHANT_A))


def test_deterministic_recommendations_by_default(client):
    a = Api(client, MERCHANT_A)
    r = a.get("/api/v1/missions/recommendations").json()
    assert r["source"] == "deterministic"
    codes = [x["template_code"] for x in r["recommendations"]]
    assert 1 <= len(codes) <= 3 and "FIRST_PAYMENT" in codes
    saving = next((x for x in r["recommendations"] if x["template_code"] == "SAVINGS_JOURNEY"), None)
    assert saving is None or (saving["affordability_check_required"] and saving["suggested_amount_millimes"] <= 10_000)


def test_ai_failure_invalid_output_and_hallucinated_ids_fall_back(client):
    Api(client, MERCHANT_A).get("/api/v1/wallet/me")
    with SessionLocal() as db:
        u = _user(db)

        def boom(ctx, available):
            raise RuntimeError("network down")

        out = R.recommend(db, u, date.today(), llm=boom)
        assert out["source"] == "deterministic_fallback" and out["recommendations"]

        def invalid(ctx, available):
            return R.RecommendationSet.model_validate_json('{"recommendations": [{"template_code": 5}]}').recommendations

        assert R.recommend(db, u, date.today(), llm=invalid)["source"] == "deterministic_fallback"

        def hallucinated(ctx, available):
            assert "raw" not in str(ctx) and "invoice" not in str(ctx)  # minimal aggregates only
            return [R.MissionRecommendation(template_code="FREE_MONEY_NOW", reason="Spend more to win big")]

        out = R.recommend(db, u, date.today(), llm=hallucinated)
        assert out["source"] == "deterministic_fallback"
        assert "FREE_MONEY_NOW" not in [x["template_code"] for x in out["recommendations"]]

        def greedy(ctx, available):
            return [R.MissionRecommendation(template_code="SAVINGS_JOURNEY", reason="Save a lot every month",
                                            suggested_amount_millimes=90_000, affordability_check_required=False),
                    R.MissionRecommendation(template_code="SAVINGS_JOURNEY", reason="Duplicate suggestion here")]

        out = R.recommend(db, u, date.today(), llm=greedy)
        assert out["source"] == "ai_validated" and len(out["recommendations"]) == 1
        rec = out["recommendations"][0]
        assert rec["suggested_amount_millimes"] == 10_000  # capped to the safe band for unknown cash flow
        assert rec["affordability_check_required"] is True


def test_quiz_reward_once_and_no_score_effect(client):
    a = Api(client, MERCHANT_A)
    snap_before = a.post("/api/v1/assessments", {}).json()
    lessons = a.get("/api/v1/learn/lessons").json()
    assert lessons and all("answer" not in q for x in lessons for q in x["quiz"])  # answers stay server-side
    code = LESSONS[0]["code"]
    right = [q["answer"] for q in LESSONS[0]["quiz"]]
    wrong = [(x + 1) % 3 for x in right]
    fail = a.post(f"/api/v1/learn/lessons/{code}/complete", {"answers": wrong}).json()
    assert not fail["passed"] and fail["points_awarded"] == 0
    ok = a.post(f"/api/v1/learn/lessons/{code}/complete", {"answers": right}).json()
    assert ok["passed"] and ok["points_awarded"] == 30
    again = a.post(f"/api/v1/learn/lessons/{code}/complete", {"answers": right}).json()
    assert again["passed"] and again["points_awarded"] == 0
    assert a.get("/api/v1/rewards/summary").json()["points"] == 30
    badges = {b["code"]: b["earned"] for b in a.get("/api/v1/rewards/summary").json()["badges"]}
    assert badges["learner"]
    snap_after = a.post("/api/v1/assessments", {}).json()
    assert (snap_after["score"], snap_after["score_status"]) == (snap_before["score"], snap_before["score_status"])
    assert a.post(f"/api/v1/learn/lessons/{code}/complete", {"answers": [0]}).status_code == 422
    assert a.post("/api/v1/learn/lessons/unknown/complete", {"answers": [0, 0, 0]}).status_code == 404
