"""Phase 2 SYNTHETIC demo seed: idempotent and non-destructive (creates only what is missing;
never touches Phase 1 history).

Creates the demo sponsor and its funded pool, campaigns and mission templates, the registered
recipient directory, a synthetic funding account, a wallet for every ordinary user (Boutique
Yasmine opens with 300 DT), an unverified partner for consent tests, and the analyst, sponsor
and demo-operator accounts. Opening balances are wallet-ledger `opening_funds` transfers from the
funding account: funding, not income, and never canonical financial history."""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models import Campaign, Institution, MissionTemplate, Sponsor, User, WalletAccount
from app.services.missions import catalog
from app.services.seed import DEMO_PASSWORD, MERCHANTS
from app.services.wallet import clock, transfers

SYSTEM_FUNDING_ID = "INC-SYSTEM-FUNDING"
SPONSOR_POOL_ID = "INC-SPONSOR-POOL"
SYSTEM_MINT_MILLIMES = 10_000_000_000  # synthetic 10 million DT source for demo funding only

DIRECTORY = [
    {"public_id": "INC-DEMO-GROCERY", "display_name": "Épicerie El Amal (SYNTHETIC grocery)", "category": "GROCERY",
     "opening": 500_000},
    {"public_id": "INC-DEMO-SUPPLIER", "display_name": "Atlas Textile Demo (SYNTHETIC supplier)",
     "category": "SUPPLIER", "opening": 500_000},
    {"public_id": "INC-DEMO-CAFE", "display_name": "Café Jasmine (SYNTHETIC café)", "category": "FOOD",
     "opening": 200_000},
    {"public_id": "INC-DEMO-UTILITY", "display_name": "Demo Water & Power Biller (SYNTHETIC utility)",
     "category": "UTILITY", "opening": 0},
    {"public_id": "INC-DEMO-CUSTOMER", "display_name": "Sami B. (SYNTHETIC registered customer)",
     "category": "PERSON", "verified_customer": True, "opening": 5_000_000},
    {"public_id": "INC-DEMO-FRIEND", "display_name": "Leila M. (SYNTHETIC friend)", "category": "PERSON",
     "opening": 1_000_000},
]
OPENING_FUNDS = {"A": 300_000, "B": 150_000}  # Boutique Yasmine 300 DT (golden persona); other tenant 150 DT

PHASE2_USERS = [
    {"email": "analyst@demo.inclusion.test", "role": "analyst",
     "display_name": "Inclusion financial analyst (SYNTHETIC)"},
    {"email": "sponsor@demo.inclusion.test", "role": "sponsor",
     "display_name": "Sponsor campaign manager (SYNTHETIC)"},
    {"email": "demo.admin@demo.inclusion.test", "role": "demo_admin",
     "display_name": "Demo operator (SYNTHETIC)"},
]
UNVERIFIED_INSTITUTION = {"name": "Institution C (SYNTHETIC unverified fintech)", "kind": "fintech",
                          "email": "institution.c@demo.inclusion.test"}


def _account(db: Session, public_id: str, **fields) -> tuple[WalletAccount, bool]:
    acc = db.scalar(select(WalletAccount).where(WalletAccount.public_id == public_id))
    if acc:
        return acc, False
    acc = WalletAccount(public_id=public_id, balance_millimes=0, **fields)
    db.add(acc)
    db.flush()
    return acc, True


def _fund(db: Session, system: WalletAccount, acc: WalletAccount, amount: int) -> None:
    """Opening funds as ledger transfers (chunks within the per-transfer cap; keys make it idempotent)."""
    now = clock.now(db)
    i, left = 0, amount
    while left > 0:
        chunk = min(left, transfers.MAX_TRANSFER_MILLIMES)
        transfers.create_transfer(db, sender=system, recipient_id=acc.id, amount_millimes=chunk, kind="opening_funds",
                                  idempotency_key=f"seed:{acc.public_id}:{i}", now=now,
                                  note="Demo opening funds (synthetic; not income)")
        left -= chunk
        i += 1


def seed_phase2(db: Session) -> dict:
    created: list[str] = []
    now = clock.now(db)
    pw = hash_password(DEMO_PASSWORD)

    system, new = _account(db, SYSTEM_FUNDING_ID, display_name="Inclusion demo funding (SYNTHETIC)",
                           category="SYSTEM", kind="system", discoverable=False)
    if new:
        system.balance_millimes = SYSTEM_MINT_MILLIMES
        created.append("system_funding")

    sponsor = db.scalar(select(Sponsor).where(Sponsor.name == catalog.SPONSOR["name"]))
    if sponsor is None:
        sponsor = Sponsor(simulated=True, **catalog.SPONSOR)
        db.add(sponsor)
        db.flush()
        created.append("sponsor")
    pool, new = _account(db, SPONSOR_POOL_ID, display_name="Demo sponsor reward pool (SYNTHETIC)", category="SPONSOR",
                         kind="sponsor_pool", sponsor_id=sponsor.id, discoverable=False)
    if new:
        _fund(db, system, pool, catalog.SPONSOR_POOL_FUNDING_MILLIMES)
        created.append("sponsor_pool")

    campaign_ids: dict[str, int] = {}
    for c in catalog.CAMPAIGNS:
        row = db.scalar(select(Campaign).where(Campaign.code == c["code"]))
        if row is None:
            row = Campaign(sponsor_id=sponsor.id, status="active", starts_at=now - timedelta(days=1),
                           ends_at=now + timedelta(days=730), pool_account_id=pool.id, stacking_allowed=True, **c)
            db.add(row)
            db.flush()
            created.append(f"campaign:{c['code']}")
        campaign_ids[c["code"]] = row.id

    for t in catalog.TEMPLATES:
        if db.scalar(select(MissionTemplate).where(MissionTemplate.code == t["code"], MissionTemplate.version == 1)):
            continue
        fields = {k: v for k, v in t.items() if k != "campaign"}
        db.add(MissionTemplate(version=1, status="active", campaign_id=campaign_ids[t["campaign"]], **fields))
        created.append(f"template:{t['code']}")
    db.flush()

    for d in DIRECTORY:
        acc, new = _account(db, d["public_id"], display_name=d["display_name"], category=d["category"],
                            kind="directory", verified_customer=d.get("verified_customer", False))
        if new:
            if d["opening"]:
                _fund(db, system, acc, d["opening"])
            created.append(f"directory:{d['public_id']}")

    for m in MERCHANTS:
        user = db.scalar(select(User).where(User.email == m["email"]))
        if user is None:
            continue
        acc = db.scalar(select(WalletAccount).where(WalletAccount.owner_user_id == user.id))
        if acc is None:
            acc, _ = _account(db, f"INC-{m['public_ref']}", display_name=user.display_name.split(" (")[0],
                              category="MERCHANT", kind="user", owner_user_id=user.id, merchant_id=user.merchant_id)
            created.append(f"wallet:{m['key']}")
        if m["key"] in OPENING_FUNDS:
            _fund(db, system, acc, OPENING_FUNDS[m["key"]])  # idempotent: same seed keys replay

    inst = db.scalar(select(Institution).where(Institution.name == UNVERIFIED_INSTITUTION["name"]))
    if inst is None:
        inst = Institution(name=UNVERIFIED_INSTITUTION["name"], kind=UNVERIFIED_INSTITUTION["kind"], simulated=True,
                           verified=False)
        db.add(inst)
        db.flush()
        db.add(User(email=UNVERIFIED_INSTITUTION["email"], password_hash=pw, role="institution",
                    display_name=inst.name, institution_id=inst.id))
        created.append("institution:unverified")

    for u in PHASE2_USERS:
        if db.scalar(select(User).where(User.email == u["email"])):
            continue
        db.add(User(email=u["email"], password_hash=pw, role=u["role"], display_name=u["display_name"],
                    sponsor_id=sponsor.id if u["role"] == "sponsor" else None))
        created.append(f"user:{u['role']}")
    db.flush()
    return {"status": "seeded" if created else "already_seeded", "created": created}
