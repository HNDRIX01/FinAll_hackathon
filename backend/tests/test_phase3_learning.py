"""Phase 3 learning challenge acceptance tests (PHASE_3.md section 5, Learn)."""

import json
from datetime import datetime
from pathlib import Path

from conftest import MERCHANT_A, MERCHANT_B, MERCHANT_C, Api
from phase2_helpers import DEMO_ADMIN, advance

Q = "/api/v1/analytics?from=2025-12-01&to=2026-11-30&as_of=2026-12-01"


def wallet(a: Api) -> int:
    return a.get("/api/v1/wallet/me").json()["spendable_millimes"]


def answer(a: Api, code: str, option: str, key: str | None = None):
    body = {"lesson_code": code, "option_id": option}
    if key:
        body["idempotency_key"] = key
    return a.post("/api/v1/learn/answer", body)


def key_of(code: str) -> str:
    from app.core.database import SessionLocal
    from app.models import LearningLesson

    with SessionLocal() as s:
        return s.query(LearningLesson).filter_by(code=code).one().correct_option_id


def wrong_of(lesson: dict) -> str:
    right = key_of(lesson["code"])
    return next(o["id"] for o in lesson["options"] if o["id"] != right)


def test_seed_copy_matches_root_and_30_unique_localized_lessons(client):
    backend = Path(__file__).resolve().parents[1]
    assert json.loads((backend / "app/data/learning_seed_v1.json").read_text(encoding="utf-8")) == \
        json.loads((backend.parent / "LEARNING_SEED.json").read_text(encoding="utf-8"))
    a = Api(client, MERCHANT_A)
    items = a.get("/api/v1/learn/practice").json()
    assert len(items) == 30 and len({i["code"] for i in items}) == 30
    assert [i["day"] for i in items] == list(range(1, 31))
    assert all(i["question"]["fr"] and i["question"]["ar-TN"] for i in items)


def test_no_answer_key_before_answering_and_enrollment_required(client):
    a = Api(client, MERCHANT_A)
    t = a.get("/api/v1/learn/today").json()
    assert t["enrolled"] is False and t["terms"]["reward_millimes"] == 5000 and t["terms"]["xp_per_day"] == 10
    assert answer(a, "learn-v1-01", "a").status_code == 409
    q = a.get("/api/v1/learn/practice/learn-v1-01").json()
    t = a.post("/api/v1/learn/enroll").json()
    for payload in (json.dumps(q), json.dumps(t)):
        assert "correct_option_id" not in payload and "explanation" not in payload
    assert t["state"] == "ready" and t["lesson"]["code"] == "learn-v1-01" and t["completed_days"] == 0
    assert a.post("/api/v1/learn/enroll").json()["completed_days"] == 0  # idempotent


def test_wrong_then_retry_credits_one_day_and_same_day_calls_never_double(client):
    a = Api(client, MERCHANT_A)
    lesson = a.post("/api/v1/learn/enroll").json()["lesson"]
    wrong = answer(a, lesson["code"], wrong_of(lesson)).json()
    assert wrong["correct"] is False and wrong["hint"]["fr"] and wrong["explanation"] is None
    assert wrong["xp_awarded"] == 0 and wrong["completed_days"] == 0 and wrong["state"] == "ready"
    ok = answer(a, lesson["code"], key_of(lesson["code"]), key="k-day1").json()
    assert ok["correct"] is True and ok["explanation"]["ar-TN"] and ok["xp_awarded"] == 10
    assert ok["completed_days"] == 1 and ok["state"] == "done_today"
    # Refresh, replay and a second submission the same day: nothing more is credited.
    assert answer(a, lesson["code"], key_of(lesson["code"]), key="k-day1").json()["replayed"] is True
    again = answer(a, lesson["code"], key_of(lesson["code"])).json()
    assert again["already_done_today"] is True and again["xp_awarded"] == 0
    p = a.get("/api/v1/learn/progress").json()
    assert p["completed_days"] == 1 and p["xp_total"] == 10
    assert a.get("/api/v1/learn/today").json()["state"] == "done_today"


def test_wrong_lesson_and_client_supplied_dates_are_refused(client):
    a = Api(client, MERCHANT_A)
    a.post("/api/v1/learn/enroll")
    assert answer(a, "learn-v1-05", "a").json()["error"]["code"] == "wrong_lesson"
    r = a.post("/api/v1/learn/answer", {"lesson_code": "learn-v1-01", "option_id": "a", "local_date": "2027-01-01"})
    assert r.status_code == 422  # no date, XP or owner fields accepted from the browser
    assert a.post("/api/v1/admin/demo/advance-clock", {"days": 1}).status_code == 403
    assert a.post("/api/v1/admin/demo/learning-progress", {"email": MERCHANT_A, "days": 29}).status_code == 403


def test_tunis_midnight_boundary_and_missed_days_keep_progress(client, db):
    from app.models import User
    from app.services.learn import challenge

    user = db.query(User).filter_by(email=MERCHANT_A).one()
    t0 = datetime(2026, 12, 6, 22, 59)  # 23:59 in Tunis (UTC+1)
    challenge.enroll(db, user, t0)
    s = challenge.today(db, user, t0)
    challenge.answer(db, user, t0, lesson_code=s["lesson"]["code"], option_id=key_of(s["lesson"]["code"]),
                     idempotency_key=None)
    t1 = datetime(2026, 12, 6, 23, 1)  # 00:01 in Tunis, the next local date: a new day
    s1 = challenge.today(db, user, t1)
    assert s1["state"] == "ready" and s1["lesson"]["day"] == 2 and s1["local_date"] == "2026-12-07"
    challenge.answer(db, user, t1, lesson_code=s1["lesson"]["code"], option_id=key_of(s1["lesson"]["code"]),
                     idempotency_key=None)
    # Three days later (two missed): progress kept, the next lesson in order, no reset.
    t2 = datetime(2026, 12, 10, 9, 0)
    s2 = challenge.today(db, user, t2)
    assert s2["completed_days"] == 2 and s2["lesson"]["day"] == 3 and s2["state"] == "ready"
    db.commit()


def test_practice_gives_feedback_but_no_credit(client):
    a = Api(client, MERCHANT_A)
    a.post("/api/v1/learn/enroll")
    r = a.post("/api/v1/learn/practice/learn-v1-12/answer", {"option_id": key_of("learn-v1-12")}).json()
    assert r["correct"] is True and r["practice"] is True and r["xp_awarded"] == 0 and r["explanation"]
    assert a.get("/api/v1/learn/progress").json()["completed_days"] == 0


def test_day_29_no_cash_day_30_one_payout_and_replay_never_pays_twice(client):
    a = Api(client, MERCHANT_A)
    admin = Api(client, DEMO_ADMIN)
    start = wallet(a)
    r = admin.post("/api/v1/admin/demo/learning-progress", {"email": MERCHANT_A, "days": 29})
    assert r.status_code == 200 and r.json()["completed_days"] == 29
    assert admin.post("/api/v1/admin/demo/learning-progress", {"email": MERCHANT_A, "days": 30}).status_code == 422
    t = a.get("/api/v1/learn/today").json()
    assert t["completed_days"] == 29 and t["reward"] is None and wallet(a) == start  # day 29: no cash
    assert [m["reached"] for m in t["milestones"]] == [True, True, True, False]
    lesson = t["lesson"]
    assert lesson["day"] == 30
    done = answer(a, lesson["code"], key_of(lesson["code"]), key="final").json()
    assert done["finished"] is True and done["completed_days"] == 30
    assert done["reward"]["status"] == "issued" and done["reward"]["cash_millimes"] == 5000
    assert wallet(a) == start + 5000
    # Replays, refreshes and new days never pay again.
    assert answer(a, lesson["code"], key_of(lesson["code"]), key="final").json()["replayed"] is True
    assert answer(a, lesson["code"], key_of(lesson["code"])).status_code == 409
    advance(admin, days=1)
    assert answer(a, lesson["code"], key_of(lesson["code"])).status_code == 409
    a.get("/api/v1/learn/today")
    assert wallet(a) == start + 5000
    cash = [e for e in a.get("/api/v1/rewards/history").json() if e["kind"] == "cash"]
    assert len([e for e in cash if e["cash_millimes"] == 5000 and e["title"] == "30-day money challenge"]) == 1
    assert a.get("/api/v1/learn/progress").json()["xp_total"] == 300


def test_no_budget_marks_unfunded_then_pays_once_when_funded(client, db):
    from app.models import Campaign

    a = Api(client, MERCHANT_A)
    admin = Api(client, DEMO_ADMIN)
    start = wallet(a)
    admin.post("/api/v1/admin/demo/learning-progress", {"email": MERCHANT_A, "days": 29})
    c = db.query(Campaign).filter_by(code="DEMO-LEARN30").one()
    budget = c.budget_cash_millimes
    c.budget_cash_millimes = c.reserved_cash_millimes + c.issued_cash_millimes  # nothing left
    db.commit()
    lesson = a.get("/api/v1/learn/today").json()["lesson"]
    done = answer(a, lesson["code"], key_of(lesson["code"])).json()
    assert done["finished"] is True and done["reward"]["status"] == "unfunded" and wallet(a) == start
    db.refresh(c)
    c.budget_cash_millimes = budget
    db.commit()
    assert a.get("/api/v1/learn/today").json()["reward"]["status"] == "issued"
    a.get("/api/v1/learn/today")
    assert wallet(a) == start + 5000


def test_learning_never_changes_the_financial_assessment_or_other_users(client):
    # Merchant C has self-reported records. The 5 DT payout is posted to history as a non-revenue
    # `incentive_reward` (existing Phase 2 rule for every cash reward), so the score, its subscores, the
    # income/expense totals and the income/expense evidence must all stay identical.
    c = Api(client, MERCHANT_C)
    b = Api(client, MERCHANT_B)
    admin = Api(client, DEMO_ADMIN)
    before = c.get(Q).json()
    admin.post("/api/v1/admin/demo/learning-progress", {"email": MERCHANT_C, "days": 29})
    lesson = c.get("/api/v1/learn/today").json()["lesson"]
    assert answer(c, lesson["code"], key_of(lesson["code"])).json()["reward"]["status"] == "issued"
    after = c.get(Q).json()
    assert after["score"]["score"] == before["score"]["score"]
    assert after["score"]["status"] == before["score"]["status"]
    assert after["score"]["subscores"] == before["score"]["subscores"]
    assert after["totals"] == before["totals"]
    assert after["evidence"]["income"] == before["evidence"]["income"]
    assert after["evidence"]["expenses"] == before["evidence"]["expenses"]
    assert b.get("/api/v1/learn/today").json()["enrolled"] is False  # progress is per user
