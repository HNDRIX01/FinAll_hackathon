"""Synthetic demo seed data (SYNTHETIC: fictional merchants, institutions and partners).

Base seed creates:
  * merchant A "golden" online boutique — starts EMPTY so the demo can show the
    empty passport and perform imports live (or run the golden path script);
  * merchant B — another tenant with partner data (isolation tests);
  * merchant C — incomplete data (self-reported only -> no score);
  * merchant D — seasonal olive farmer (descriptive history only);
  * institutions A/B, an operator reviewer, partner registry, issuer registry,
    server-owned partner account links.
All demo passwords are public demo values; never reuse them.
"""

from __future__ import annotations

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models import (
    Institution,
    KnownIssuer,
    Merchant,
    Partner,
    PartnerAccountLink,
    User,
)
from app.services.evidence.policy import EvidenceFacts, assess_evidence
from app.services.evidence.posting import EventSpec, Poster, SourceInfo
from app.services.partners.registry import DEMO_ISSUERS, DEMO_PARTNERS

DEMO_PASSWORD = "demo1234"

MERCHANTS = [
    {"key": "A", "public_ref": "MRC-A-1001", "display_name": "Boutique Yasmine (SYNTHETIC online merchant)",
     "sector": "online_merchant", "is_seasonal": False, "email": "merchant.a@demo.inclusion.test",
     "links": {"mock-delivery-sdx": "SDX-M-1001", "mock-supplier-fst": "FST-C-501", "mock-supplier-ges": "GES-0042"}},
    {"key": "B", "public_ref": "MRC-B-2002", "display_name": "Atelier Nour (SYNTHETIC artisan, other tenant)",
     "sector": "artisan", "is_seasonal": False, "email": "merchant.b@demo.inclusion.test",
     "links": {"mock-delivery-sdx": "SDX-M-2002", "mock-supplier-fst": "FST-C-777"}},
    {"key": "C", "public_ref": "MRC-C-3003", "display_name": "Epicerie Salem (SYNTHETIC shop, incomplete data)",
     "sector": "shop", "is_seasonal": False, "email": "merchant.c@demo.inclusion.test", "links": {}},
    {"key": "D", "public_ref": "MRC-D-4004", "display_name": "Ferme Zitouna (SYNTHETIC seasonal olive farmer)",
     "sector": "farmer", "is_seasonal": True, "email": "farmer.d@demo.inclusion.test", "links": {}},
]
INSTITUTIONS = [
    {"name": "Institution A (SYNTHETIC bank)", "kind": "bank", "email": "institution.a@demo.inclusion.test"},
    {"name": "Institution B (SYNTHETIC microfinance)", "kind": "microfinance",
     "email": "institution.b@demo.inclusion.test"},
]
REVIEWER_EMAIL = "reviewer@demo.inclusion.test"


def seed_base(db: Session) -> dict:
    if db.scalar(select(User).where(User.email == REVIEWER_EMAIL)):
        return {"status": "already_seeded"}
    pw = hash_password(DEMO_PASSWORD)
    for p in DEMO_PARTNERS:
        db.add(Partner(environment="mock", live_enabled=False, **p))
    db.flush()
    for i in DEMO_ISSUERS:
        db.add(KnownIssuer(**i))
    ids = {}
    for m in MERCHANTS:
        row = Merchant(public_ref=m["public_ref"], display_name=m["display_name"], sector=m["sector"],
                       is_seasonal=m["is_seasonal"], simulated=True)
        db.add(row)
        db.flush()
        ids[m["key"]] = row.id
        db.add(User(email=m["email"], password_hash=pw, role="merchant", display_name=m["display_name"],
                    merchant_id=row.id))
        for pid, ref in m["links"].items():
            db.add(PartnerAccountLink(merchant_id=row.id, partner_id=pid, external_merchant_ref=ref))
    for inst in INSTITUTIONS:
        row = Institution(name=inst["name"], kind=inst["kind"], simulated=True)
        db.add(row)
        db.flush()
        db.add(User(email=inst["email"], password_hash=pw, role="institution", display_name=inst["name"],
                    institution_id=row.id))
    db.add(User(email=REVIEWER_EMAIL, password_hash=pw, role="reviewer",
                display_name="Inclusion operator reviewer (SYNTHETIC)"))
    db.flush()
    _seed_incomplete_merchant(db, ids["C"])
    _seed_seasonal_farmer(db, ids["D"])
    return {"status": "seeded", "merchant_ids": ids}


def _manual(db: Session, merchant_id: int, entries: list[tuple[date, str, int, str]], ledger: bool = False) -> None:
    poster = Poster(db, merchant_id, None)
    for i, (d, kind, amount, desc) in enumerate(entries):
        facts = (EvidenceFacts(source_kind="ledger_document", document_type="ledger", merchant_reviewed=True)
                 if ledger else EvidenceFacts(source_kind="manual_entry"))
        src = SourceInfo(source_kind=facts.source_kind, assessment=assess_evidence(facts), simulated=True)
        sale = kind == "sale"
        poster.post(EventSpec(kind="sale" if sale else "payment", category="cash_sale" if sale else "operating_expense",
                              flow="in" if sale else "out", amount_millimes=amount, event_date=d, status="settled",
                              namespace="seed-ledger" if ledger else "manual", ref=f"seed-{merchant_id}-{i}",
                              simulated=True, description=f"SYNTHETIC seed: {desc}"), src)


def _seed_incomplete_merchant(db: Session, merchant_id: int) -> None:
    _manual(db, merchant_id, [
        (date(2026, 9, 14), "sale", 420000, "Weekly cash sales (self-reported)"),
        (date(2026, 10, 12), "sale", 455000, "Weekly cash sales (self-reported)"),
        (date(2026, 11, 9), "expense", 180000, "Wholesale restock (self-reported)"),
    ])


def _seed_seasonal_farmer(db: Session, merchant_id: int) -> None:
    entries = []
    for year in (2024, 2025):
        entries += [(date(year, 11, 20), "sale", 2_400_000, "Olive harvest sale to mill (synthetic)"),
                    (date(year + 1, 1, 15), "sale", 3_100_000, "Olive oil sale to cooperative (synthetic)"),
                    (date(year, 10, 5), "expense", 650_000, "Harvest labour (synthetic)")]
    _manual(db, merchant_id, entries, ledger=True)
