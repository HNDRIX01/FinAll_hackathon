"""PHASE_2.md acceptance 1-3 and 5: simulated Pay, canonical bridge, missions, rewards, budgets."""

from __future__ import annotations

import threading

from conftest import MERCHANT_A, MERCHANT_B, Api, SessionLocal
from phase2_helpers import DEMO_ADMIN, SPONSOR, advance, pay, post_key, recipients, top_up, user_id
from sqlalchemy import select

from app.models import (
    Campaign,
    CanonicalEvent,
    RewardLedger,
    User,
    WalletAccount,
    WalletTransfer,
)
from app.services.missions import rewards
from app.services.wallet import clock


def _balance(public_id: str) -> int:
    with SessionLocal() as db:
        return db.scalar(select(WalletAccount.balance_millimes).where(WalletAccount.public_id == public_id))


def _wallet_events(merchant_ref_id: int) -> list[CanonicalEvent]:
    with SessionLocal() as db:
        return list(db.scalars(select(CanonicalEvent).where(CanonicalEvent.merchant_id == merchant_ref_id,
                                                            CanonicalEvent.external_namespace == "wallet")).all())


def _merchant_id(email: str) -> int:
    with SessionLocal() as db:
        return db.scalar(select(User.merchant_id).where(User.email == email))


def test_seed_opening_state_is_funding_not_history(client):
    a = Api(client, MERCHANT_A)
    me = a.get("/api/v1/wallet/me").json()
    assert me["spendable_millimes"] == 300_000 and me["savings_millimes"] == 0
    assert me["points"] == 0 and me["level"] == "Starter" and me["total_assets_millimes"] == 300_000
    assert _wallet_events(_merchant_id(MERCHANT_A)) == []  # opening funds are not income
    rec = a.get("/api/v1/wallet/recipients").json()
    assert {"INC-DEMO-GROCERY", "INC-DEMO-SUPPLIER", "INC-DEMO-CAFE", "INC-DEMO-UTILITY", "INC-DEMO-CUSTOMER",
            "INC-DEMO-FRIEND"} <= {r["public_id"] for r in rec}
    assert all("balance_millimes" not in r for r in rec)  # never expose counterparties' balances
    assert "INC-SYSTEM-FUNDING" not in {r["public_id"] for r in rec}


def test_acceptance_1_first_payment_grocery_idempotency_and_split(client):
    a, admin = Api(client, MERCHANT_A), Api(client, DEMO_ADMIN)
    rec = recipients(a)
    grocery = rec["INC-DEMO-GROCERY"]
    assert a.post("/api/v1/missions/GROCERY_HABIT/enroll").status_code == 201
    grocery_before = _balance("INC-DEMO-GROCERY")

    r = pay(a, grocery, 25_000, key="pay-1")
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["receipt"]["amount_millimes"] == 25_000 and body["receipt"]["status"] == "settled"
    assert body["receipt"]["classification"] == "grocery_purchase"
    assert body["spendable_millimes"] == 276_000  # 300 - 25 + 1 DT first-payment reward
    assert _balance("INC-DEMO-GROCERY") == grocery_before + 25_000
    prog = {p["code"]: p for p in body["mission_progress"]}
    assert prog["FIRST_PAYMENT"]["status"] == "issued" and prog["FIRST_PAYMENT"]["counted"]
    assert {e["kind"] for e in prog["FIRST_PAYMENT"]["rewards"]} == {"points", "cash"}
    assert (prog["GROCERY_HABIT"]["progress"], prog["GROCERY_HABIT"]["target"]) == (1, 5)
    assert a.get("/api/v1/rewards/summary").json()["points"] == 50

    # One settled transfer and one canonical purchase event (+ the separate incentive inflow, never revenue).
    events = _wallet_events(_merchant_id(MERCHANT_A))
    purchase = [e for e in events if e.category == "everyday_purchase"]
    assert len(purchase) == 1 and purchase[0].confidence == 100 and purchase[0].simulated
    assert [e.category for e in events if e.flow == "in"] == ["incentive_reward"]

    # Retry with the same key: same receipt, nothing changes.
    again = pay(a, grocery, 25_000, key="pay-1")
    assert again.status_code == 200 and again.json()["replayed"]
    assert again.json()["receipt"]["transaction_id"] == body["receipt"]["transaction_id"]
    assert a.get("/api/v1/wallet/me").json()["spendable_millimes"] == 276_000
    assert len(_wallet_events(_merchant_id(MERCHANT_A))) == 2
    # Same key, different payload: conflict.
    assert pay(a, grocery, 30_000, key="pay-1").status_code == 409

    # Same-day split purchase does not add a second grocery day.
    split = pay(a, grocery, 3_000).json()
    g = {p["code"]: p for p in split["mission_progress"]}["GROCERY_HABIT"]
    assert g["progress"] == 1 and not g["counted"] and "once" in g["reason"]

    for _ in range(4):  # four more distinct days
        advance(admin, days=1)
        pay(a, grocery, 2_000)
    missions = {m["code"]: m for m in a.get("/api/v1/missions").json()["missions"]}
    assert missions["GROCERY_HABIT"]["state"] == "reward_pending"  # cash held 24 h
    advance(admin, days=1)
    missions = {m["code"]: m for m in a.get("/api/v1/missions").json()["missions"]}
    assert missions["GROCERY_HABIT"]["state"] == "issued"
    summary = a.get("/api/v1/rewards/summary").json()
    assert summary["points"] == 150 and summary["cash_issued_millimes"] == 3_000
    # 300 - 25 - 3 - 4x2 + 1 + 2
    assert a.get("/api/v1/wallet/me").json()["spendable_millimes"] == 267_000
    with SessionLocal() as db:
        keys = db.scalars(select(RewardLedger.issue_key)).all()
    assert len(keys) == len(set(keys))  # each reward component exactly once


def test_acceptance_2_friend_customer_sale_and_topup_classification(client):
    a, admin = Api(client, MERCHANT_A), Api(client, DEMO_ADMIN)
    rec = recipients(a)
    r = pay(a, rec["INC-DEMO-FRIEND"], 20_000).json()
    assert r["receipt"]["classification"] == "p2p_transfer"
    first = {p["code"]: p for p in r["mission_progress"]}["FIRST_PAYMENT"]
    assert not first["counted"] and first["status"] != "issued"
    assert a.get("/api/v1/rewards/summary").json()["points"] == 0

    uid = user_id(a)
    sale = post_key(admin, "/api/v1/admin/demo/scenario/customer-payment",
                    {"user_id": uid, "amount_millimes": 40_000, "reference": "ORDER-7781"})
    assert sale.status_code == 201, sale.text
    assert sale.json()["receipt"]["classification"] == "customer_sale"
    gift = post_key(admin, "/api/v1/admin/demo/scenario/customer-payment",
                    {"user_id": uid, "amount_millimes": 15_000, "from_account": "INC-DEMO-FRIEND"})
    assert gift.json()["receipt"]["classification"] == "p2p_transfer"  # a gift is not a sale
    no_ref = post_key(admin, "/api/v1/admin/demo/scenario/customer-payment", {"user_id": uid, "amount_millimes": 9_000})
    assert no_ref.json()["receipt"]["classification"] == "p2p_transfer"  # no sale reference: not presumed revenue
    top_up(admin, uid, 50_000)

    events = _wallet_events(_merchant_id(MERCHANT_A))
    sales = [e for e in events if e.kind == "sale"]
    assert len(sales) == 1 and sales[0].amount_millimes == 40_000 and sales[0].category == "app_sale"
    assert not any(e.amount_millimes == 50_000 for e in events)  # top-up never enters financial history
    assert {e.category for e in events} == {"p2p_transfer_out", "app_sale", "p2p_transfer_in"}
    assert a.get("/api/v1/rewards/summary").json()["points"] == 50  # FIRST_MERCHANT_RECEIPT only

    # Phase 1 owner self-access still works. The default window is the 12 complete months before
    # today, so ask explicitly for the current month that contains the wallet events.
    d = sales[0].event_date
    analytics = a.get(f"/api/v1/analytics?from={d.replace(day=1)}&to={d}&as_of={d}").json()
    assert analytics["totals"]["gross_revenue_millimes"] == 40_000  # the sale once; gifts/top-ups excluded
    assert analytics["totals"]["cash_receipts_millimes"] == 40_000  # transfers in are not operating receipts
    assert a.get("/api/v1/wallet/me").json()["spendable_millimes"] == 300_000 - 20_000 + 40_000 + 15_000 + 9_000 + 50_000


def test_acceptance_3_rejections_and_isolation(client):
    a, b = Api(client, MERCHANT_A), Api(client, MERCHANT_B)
    rec = recipients(a)
    own = a.get("/api/v1/wallet/me").json()["account"]["id"]
    assert pay(a, rec["INC-DEMO-GROCERY"], 0).status_code == 422
    assert pay(a, rec["INC-DEMO-GROCERY"], -5).status_code == 422
    assert pay(a, own, 1_000).json()["error"]["code"] == "self_transfer"
    insufficient = pay(a, rec["INC-DEMO-GROCERY"], 400_000)
    assert insufficient.status_code == 422 and insufficient.json()["error"]["code"] == "insufficient_funds"
    assert pay(a, 999_999, 1_000).status_code == 404
    with SessionLocal() as db:
        system_id = db.scalar(select(WalletAccount.id).where(WalletAccount.public_id == "INC-SYSTEM-FUNDING"))
    assert pay(a, system_id, 1_000).status_code == 404  # not a registered recipient
    assert client.post("/api/v1/wallet/transfers", json={"recipient_id": own, "amount_millimes": 1}).status_code == 401
    assert a.c.post("/api/v1/wallet/transfers", json={"recipient_id": rec["INC-DEMO-GROCERY"],
                                                      "amount_millimes": 1_000}, headers=a.h).status_code == 422
    # Client cannot supply sender, category or reward fields.
    extra = post_key(a, "/api/v1/wallet/transfers", {"recipient_id": rec["INC-DEMO-GROCERY"], "amount_millimes": 1_000,
                                                     "category": "GROCERY"})
    assert extra.status_code == 422
    with SessionLocal() as db:
        assert db.scalar(select(WalletTransfer).where(WalletTransfer.kind == "payment")) is None  # failures: no effect
    assert a.get("/api/v1/wallet/me").json()["spendable_millimes"] == 300_000

    t = pay(a, rec["INC-DEMO-GROCERY"], 10_000).json()["receipt"]
    assert b.get(f"/api/v1/wallet/transfers/{t['id']}").status_code == 404  # wrong owner
    assert b.post(f"/api/v1/wallet/transfers/{t['id']}/refund", {"amount_millimes": 1}).status_code in (404, 422)
    assert Api(client, "institution.a@demo.inclusion.test").get("/api/v1/wallet/me").status_code == 403


def test_concurrent_transfers_cannot_overdraw(client):
    a = Api(client, MERCHANT_A)
    grocery = recipients(a)["INC-DEMO-GROCERY"]
    with SessionLocal() as db:
        sender = db.scalar(select(WalletAccount).where(WalletAccount.public_id == "INC-MRC-A-1001"))
        sender_id = sender.id

    results: list[str] = []

    def worker(i: int) -> None:
        from app.core.errors import DomainError
        from app.services import dispatcher
        from app.services.wallet import transfers

        with SessionLocal() as db:
            try:
                s = db.get(WalletAccount, sender_id)
                now = clock.now(db)
                t, _ = transfers.create_transfer(db, sender=s, recipient_id=grocery, amount_millimes=50_000,
                                                 kind="payment", idempotency_key=f"conc-{i}", now=now)
                dispatcher.dispatch_transfer(db, t, now)
                db.commit()
                results.append("ok")
            except DomainError as e:
                db.rollback()
                results.append(e.code)
            except Exception as e:  # noqa: BLE001 - e.g. SQLite busy: must still leave no partial effect
                db.rollback()
                results.append(type(e).__name__)

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(10)]
    for th in threads:
        th.start()
    for th in threads:
        th.join()
    ok = results.count("ok")
    with SessionLocal() as db:
        bal = db.get(WalletAccount, sender_id).balance_millimes
        n = len(db.scalars(select(WalletTransfer).where(WalletTransfer.sender_account_id == sender_id,
                                                        WalletTransfer.kind == "payment")).all())
        reward = sum(e.cash_millimes for e in db.scalars(select(RewardLedger).where(
            RewardLedger.kind == "cash", RewardLedger.status == "issued")).all())
    assert 1 <= ok <= 6 and n == ok
    assert bal >= 0 and bal == 300_000 - 50_000 * ok + reward


def test_reversal_adjusts_history_missions_and_rewards_once(client):
    a, admin = Api(client, MERCHANT_A), Api(client, DEMO_ADMIN)
    grocery = recipients(a)["INC-DEMO-GROCERY"]
    t = pay(a, grocery, 25_000).json()
    assert t["spendable_millimes"] == 276_000
    tid = t["receipt"]["id"]
    body = {"transfer_id": tid, "amount_millimes": 21_000}  # 4 DT remain: below the 5 DT minimum
    r = post_key(admin, "/api/v1/admin/demo/scenario/refund", body, key="refund-1")
    assert r.status_code == 201, r.text
    assert post_key(admin, "/api/v1/admin/demo/scenario/refund", body, key="refund-1").status_code == 200  # replay
    over = post_key(admin, "/api/v1/admin/demo/scenario/refund", {"transfer_id": tid, "amount_millimes": 5_000})
    assert over.json()["error"]["code"] == "reversal_exceeds_original"
    me = a.get("/api/v1/wallet/me").json()
    assert me["spendable_millimes"] == 276_000 + 21_000 - 1_000  # reward recovered once, never negative
    assert me["points"] == 0
    receipt = a.get(f"/api/v1/wallet/transfers/{tid}").json()
    first = {p["code"]: p for p in receipt["mission_progress"]}["FIRST_PAYMENT"]
    assert first["status"] == "reversed" and "refunded" in first["reason"]
    events = _wallet_events(_merchant_id(MERCHANT_A))
    refunds = [e for e in events if e.kind == "refund"]
    assert len(refunds) == 1 and refunds[0].amount_millimes == 21_000
    assert {e.category for e in events} >= {"everyday_purchase", "incentive_reward", "incentive_reward_recovery"}


def test_reward_reversal_due_when_balance_insufficient(client):
    a, admin = Api(client, MERCHANT_A), Api(client, DEMO_ADMIN)
    rec = recipients(a)
    grocery = rec["INC-DEMO-GROCERY"]
    a.post("/api/v1/missions/GROCERY_HABIT/enroll")
    first_ids = []
    for i in range(5):
        if i:
            advance(admin, days=1)
        first_ids.append(pay(a, grocery, 1_000).json()["receipt"]["id"])
    advance(admin, days=1)  # release the held 2 DT
    me = a.get("/api/v1/wallet/me").json()
    pay(a, rec["INC-DEMO-FRIEND"], me["spendable_millimes"])  # spend everything
    assert a.get("/api/v1/wallet/me").json()["spendable_millimes"] == 0
    post_key(admin, "/api/v1/admin/demo/scenario/refund", {"transfer_id": first_ids[-1], "amount_millimes": 1_000})
    me = a.get("/api/v1/wallet/me").json()
    assert me["spendable_millimes"] == 1_000 and me["reward_reversal_due_millimes"] == 2_000  # never negative
    with SessionLocal() as db:
        statuses = {e.issue_key: e.status for e in db.scalars(select(RewardLedger)).all()}
    assert "reversal_due" in statuses.values()


def test_acceptance_5_budget_exhaustion_expiry_and_roles(client):
    a, b, s = Api(client, MERCHANT_A), Api(client, MERCHANT_B), Api(client, SPONSOR)
    with SessionLocal() as db:
        c = db.scalar(select(Campaign).where(Campaign.code == "DEMO-ONBOARDING"))
        c.issued_cash_millimes = c.budget_cash_millimes - 1_000  # exactly one 1 DT reward left
        db.commit()
    ra = pay(a, recipients(a)["INC-DEMO-GROCERY"], 10_000).json()
    rb = pay(b, recipients(b)["INC-DEMO-GROCERY"], 10_000).json()
    cash_a = [e for p in ra["mission_progress"] for e in p["rewards"] if e["kind"] == "cash"]
    cash_b = [e for p in rb["mission_progress"] for e in p["rewards"] if e["kind"] == "cash"]
    assert cash_a[0]["status"] == "issued" and cash_b[0]["status"] == "unfunded"
    assert rb["spendable_millimes"] == 140_000  # nobody is debited, nothing is promised
    with SessionLocal() as db:
        c = db.scalar(select(Campaign).where(Campaign.code == "DEMO-ONBOARDING"))
        assert c.budget_cash_millimes - c.reserved_cash_millimes - c.issued_cash_millimes == 0

    # Roles: ordinary users cannot create campaigns; sponsors see aggregates only.
    assert a.post("/api/v1/admin/campaigns", {"code": "X-1", "name": "x", "budget_cash_millimes": 0}).status_code == 403
    camps = s.get("/api/v1/admin/campaigns").json()
    cid = next(c["id"] for c in camps["campaigns"] if c["code"] == "DEMO-ONBOARDING")
    metrics = s.get(f"/api/v1/admin/campaigns/{cid}/metrics").json()
    text = str(metrics)
    assert "merchant.a@" not in text and "Boutique" not in text and "user_id" not in text
    for path in ("/api/v1/progress/summary", "/api/v1/assessments", "/api/v1/analyst/purposes",
                 "/api/v1/institution/access-requests", "/api/v1/wallet/me", "/api/v1/analytics"):
        assert s.get(path).status_code == 403, path
    too_big = s.post("/api/v1/admin/campaigns", {"code": "BIG-1", "name": "Too big", "budget_cash_millimes": 50_000_000})
    assert too_big.json()["error"]["code"] == "budget_exceeds_pool"


def test_concurrent_reward_issuance_never_overspends(client):
    Api(client, MERCHANT_A).get("/api/v1/wallet/me")
    with SessionLocal() as db:
        c = db.scalar(select(Campaign).where(Campaign.code == "DEMO-LITERACY"))
        c.issued_cash_millimes = c.budget_cash_millimes - 3_000
        db.commit()
        cid = c.id
        uid = db.scalar(select(User.id).where(User.email == MERCHANT_A))
    out: list[str] = []

    def worker(i: int) -> None:
        with SessionLocal() as db:
            try:
                camp = db.get(Campaign, cid)
                e = rewards.grant_cash(db, user_id=uid, campaign=camp, user_mission_id=None, key=f"conc:{i}",
                                       amount=1_000, title="t", hold_hours=0, now=clock.now(db))
                db.commit()
                out.append(e.status)
            except Exception as e:  # noqa: BLE001
                db.rollback()
                out.append(type(e).__name__)

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(10)]
    for th in threads:
        th.start()
    for th in threads:
        th.join()
    with SessionLocal() as db:
        c = db.get(Campaign, cid)
        assert c.issued_cash_millimes + c.reserved_cash_millimes <= c.budget_cash_millimes
    assert out.count("issued") <= 3


def test_expired_or_paused_campaign_blocks_award(client):
    a = Api(client, MERCHANT_A)
    with SessionLocal() as db:
        c = db.scalar(select(Campaign).where(Campaign.code == "DEMO-ONBOARDING"))
        c.status = "paused"
        db.commit()
    r = pay(a, recipients(a)["INC-DEMO-GROCERY"], 10_000).json()
    statuses = {e["kind"]: e["status"] for p in r["mission_progress"] for e in p["rewards"]}
    assert statuses == {"points": "unfunded", "cash": "unfunded"}
    assert r["spendable_millimes"] == 290_000
