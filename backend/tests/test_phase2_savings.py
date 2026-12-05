"""PHASE_2.md acceptance 4: savings journey, milestones, capped match, anti-cycling, pause,
emergency withdrawal and calendar-month boundaries (demo clock, no real dates altered)."""

from __future__ import annotations

from datetime import date

from conftest import MERCHANT_A, Api, SessionLocal
from phase2_helpers import DEMO_ADMIN, advance, post_key, top_up, user_id
from sqlalchemy import select

from app.models import CanonicalEvent, RewardLedger, SavingsGoal
from app.services.savings import periods as P
from app.services.wallet.clock import add_months_clamped


def _goal(a: Api, monthly: int = 100_000, months: int = 12, match: bool = True) -> dict:
    r = a.post("/api/v1/savings/goals", {"purpose": "Emergency fund", "monthly_target_millimes": monthly,
                                         "duration_months": months, "affordability_confirmed": True,
                                         "join_match": match})
    assert r.status_code == 201, r.text
    return r.json()


def _deposit(a: Api, gid: int, amount: int, key: str | None = None):
    return post_key(a, f"/api/v1/savings/goals/{gid}/deposit", {"amount_millimes": amount}, key)


def _withdraw(a: Api, gid: int, amount: int, key: str | None = None):
    return post_key(a, f"/api/v1/savings/goals/{gid}/withdraw", {"amount_millimes": amount}, key)


def test_affordability_confirmation_required(client):
    a = Api(client, MERCHANT_A)
    r = a.post("/api/v1/savings/goals", {"monthly_target_millimes": 10_000, "affordability_confirmed": False})
    assert r.status_code == 422 and r.json()["error"]["code"] == "affordability_required"


def test_acceptance_4_twelve_month_journey_bonuses_and_match_cap(client):
    a, admin = Api(client, MERCHANT_A), Api(client, DEMO_ADMIN)
    uid = user_id(a)
    g = _goal(a)
    r = _deposit(a, g["id"], 100_000, key="dep-1")
    assert r.status_code == 201, r.text
    me = a.get("/api/v1/wallet/me").json()
    assert (me["spendable_millimes"], me["savings_millimes"], me["total_assets_millimes"]) == (200_000, 100_000, 300_000)
    assert _deposit(a, g["id"], 100_000, key="dep-1").status_code == 200  # replay: nothing moves twice
    assert a.get("/api/v1/wallet/me").json()["savings_millimes"] == 100_000
    assert _deposit(a, g["id"], 50_000, key="dep-1").status_code == 409

    advance(admin, months=1)
    goal = a.get(f"/api/v1/savings/goals/{g['id']}").json()
    assert goal["qualifying_months"] == 1 and goal["periods"][0]["qualified"] and goal["periods"][0]["milestone"] == 1
    me = a.get("/api/v1/wallet/me").json()
    assert me["spendable_millimes"] == 200_000 + 2_000 + 5_000  # +2 DT milestone, +5 DT match (5% of 100 DT)
    advance(admin, days=1)  # a repeated clock tick earns nothing extra
    a.get(f"/api/v1/savings/goals/{g['id']}")
    assert a.get("/api/v1/wallet/me").json()["spendable_millimes"] == 207_000

    for _ in range(11):  # months 2..12 with new demo funds (fixture top-ups: not revenue)
        top_up(admin, uid, 100_000)
        assert _deposit(a, g["id"], 100_000).status_code == 201
        advance(admin, months=1)
    goal = a.get(f"/api/v1/savings/goals/{g['id']}").json()
    assert goal["status"] == "completed" and goal["qualifying_months"] == 12
    assert goal["balance_millimes"] == 1_200_000  # 1200 DT own principal
    assert goal["sponsor_match"]["matched_total_millimes"] == 60_000  # 5% of 1200 DT = cap 60 DT
    with SessionLocal() as db:
        entries = db.scalars(select(RewardLedger).where(RewardLedger.user_id == uid, RewardLedger.kind == "cash",
                                                        RewardLedger.status == "issued")).all()
        milestone = sum(e.cash_millimes for e in entries if e.issue_key.startswith("savings:"))
        match = sum(e.cash_millimes for e in entries if e.issue_key.startswith("match:"))
        assert milestone == 30_000 and match == 60_000  # 2+5+8+15 DT; matches capped
        # Savings movements never become canonical income/expense.
        mid = db.scalar(select(SavingsGoal.user_id).where(SavingsGoal.id == g["id"]))
        assert mid == uid
        assert not db.scalars(select(CanonicalEvent).where(CanonicalEvent.description.ilike("%saving%"))).all()
    advance(admin, months=1)  # finished goal: no further rewards
    assert a.get(f"/api/v1/savings/goals/{g['id']}").json()["qualifying_months"] == 12


def test_deposit_withdraw_cycling_earns_nothing_extra(client):
    a, admin = Api(client, MERCHANT_A), Api(client, DEMO_ADMIN)
    g = _goal(a)
    for _ in range(3):  # cycling inside the first month
        _deposit(a, g["id"], 100_000)
        _withdraw(a, g["id"], 100_000)
    _deposit(a, g["id"], 100_000)
    advance(admin, months=1)
    goal = a.get(f"/api/v1/savings/goals/{g['id']}").json()
    assert goal["sponsor_match"]["matched_total_millimes"] == 5_000  # matched once on 100 DT retained
    # Month 2: withdraw and redeposit the same (already matched) principal.
    _withdraw(a, g["id"], 100_000)
    _deposit(a, g["id"], 100_000)
    advance(admin, months=1)
    goal = a.get(f"/api/v1/savings/goals/{g['id']}").json()
    assert goal["sponsor_match"]["matched_total_millimes"] == 5_000  # no renewed match
    assert goal["qualifying_months"] == 1 and not goal["periods"][1]["qualified"]


def test_emergency_withdrawal_keeps_vested_reward_and_requires_rebuild(client):
    a, admin = Api(client, MERCHANT_A), Api(client, DEMO_ADMIN)
    g = _goal(a, match=False)
    _deposit(a, g["id"], 100_000)
    advance(admin, months=1)
    assert a.get("/api/v1/wallet/me").json()["spendable_millimes"] == 202_000
    w = _withdraw(a, g["id"], 100_000)  # always allowed, no fee
    assert w.status_code == 201 and w.json()["spendable_millimes"] == 302_000
    assert _withdraw(a, g["id"], 1).json()["error"]["code"] == "insufficient_savings"
    with SessionLocal() as db:
        assert db.scalar(select(RewardLedger.status).where(RewardLedger.issue_key == f"savings:{g['id']}:m1")) \
            == "issued"  # vested bonus kept
    _deposit(a, g["id"], 100_000)  # only 100 DT again: below the 200 DT planned by month 2
    advance(admin, months=1)
    goal = a.get(f"/api/v1/savings/goals/{g['id']}").json()
    assert goal["qualifying_months"] == 1 and "rebuild" in goal["periods"][1]["explanation"]


def test_paused_period_does_not_qualify_and_extends_journey(client):
    a, admin = Api(client, MERCHANT_A), Api(client, DEMO_ADMIN)
    g = _goal(a, monthly=10_000, months=2, match=False)
    _deposit(a, g["id"], 10_000)
    advance(admin, months=1)
    assert a.post(f"/api/v1/savings/goals/{g['id']}/pause").json()["status"] == "paused"
    _deposit(a, g["id"], 10_000)
    advance(admin, months=1)
    goal = a.get(f"/api/v1/savings/goals/{g['id']}").json()
    assert goal["periods"][1]["paused"] and not goal["periods"][1]["qualified"]
    assert goal["status"] == "paused" and goal["qualifying_months"] == 1
    a.post(f"/api/v1/savings/goals/{g['id']}/resume")
    _deposit(a, g["id"], 20_000)  # rebuild to the cumulative plan (30 DT >= 2 x 10 DT)
    advance(admin, months=1)
    goal = a.get(f"/api/v1/savings/goals/{g['id']}").json()
    assert goal["qualifying_months"] == 2 and goal["status"] == "completed"  # journey extended by one period


def test_insufficient_spendable_balance_and_isolation(client):
    a, b = Api(client, MERCHANT_A), Api(client, "merchant.b@demo.inclusion.test")
    g = _goal(a)
    r = _deposit(a, g["id"], 400_000)
    assert r.json()["error"]["code"] == "insufficient_funds"
    assert b.get(f"/api/v1/savings/goals/{g['id']}").status_code == 404
    assert _deposit(b, g["id"], 1_000).status_code == 404


def test_calendar_month_boundaries_clamp_end_of_month():
    assert P.period_bounds(date(2027, 1, 31), 1) == (date(2027, 1, 31), date(2027, 2, 28))
    assert P.period_bounds(date(2027, 1, 31), 2) == (date(2027, 2, 28), date(2027, 3, 31))
    assert P.period_bounds(date(2028, 1, 31), 1)[1] == date(2028, 2, 29)  # leap year
    assert add_months_clamped(date(2026, 12, 15), 1) == date(2027, 1, 15)
    moves = [P.Move(date(2027, 1, 31), "deposit", 10_000)]
    # Not closable before the boundary: the period still contains Feb 27.
    r = P.evaluate_period(moves=moves, start_anchor=date(2027, 1, 31), index=1, monthly_target=10_000,
                          qualifying_so_far=0, milestones={"1": 2000}, bonus_paid_so_far=0, bonus_cap=30_000,
                          match_enabled=True, match_pct=5, match_cap=60_000, matched_so_far=0, high_water=0,
                          retention_days=7)
    assert r.qualified and r.milestone_bonus == 2_000 and r.match == 500 and r.end == date(2027, 2, 28)


def test_retention_window_blocks_last_minute_deposit_match():
    moves = [P.Move(date(2027, 3, 1), "deposit", 10_000), P.Move(date(2027, 3, 30), "deposit", 50_000)]
    r = P.evaluate_period(moves=moves, start_anchor=date(2027, 3, 1), index=1, monthly_target=10_000,
                          qualifying_so_far=0, milestones={}, bonus_paid_so_far=0, bonus_cap=30_000,
                          match_enabled=True, match_pct=5, match_cap=60_000, matched_so_far=0, high_water=0,
                          retention_days=7)
    assert r.retained == 10_000 and r.match == 500  # the late 50 DT is not yet retained 7 days
