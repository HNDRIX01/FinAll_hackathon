"""End-to-end golden path (README section 13) + reconciliation against totals computed
independently by the fixture generator (no double counting across overlapping sources)."""

import json
from pathlib import Path

from conftest import MERCHANT_A, Api

from scripts.golden_path import run_golden_path

EXPECTED = json.loads((Path(__file__).resolve().parents[1] / "fixtures" / "expected_totals.json").read_text())["merchants"]["A"]
FULL = "/api/v1/analytics?from=2024-12-01&to=2026-11-30&as_of=2026-12-01"


def test_golden_path_end_to_end(client):
    log = run_golden_path(client=client)
    assert log["1_empty_passport"] == {"status": "no_data", "score": None}
    assert log["2_delivery_preview"]["invalid"] == 0
    d = log["2_delivery_confirmed"]
    assert d["settlements_checked"] == EXPECTED["settlements"] and d["settlement_mismatches"] == 0
    assert all(c == 90 for _, c, _ in log["3_stamped_invoice_confidence"])
    assert log["3_ledger_and_manual"]["manual_confidence"] == 30
    assert log["4_native_payments"] == {"settled_confidence": 100, "repeat_created": False, "pending_status": "pending"}
    assert log["5_overlap_export"]["created"] == 0 and log["5_overlap_export"]["conflicts"] == 0
    assert log["5_mismatch_invoice"]["conflicts"] == 1
    assert log["5_repeat_upload"]["status"] == "duplicate"
    assert log["6_before_review"]["score"] is None
    final = log["6_analytics"]
    assert final["status"] == "complete" and final["score"] is not None
    assert all(v is not None for v in final["subscores"].values())
    assert final["evidence_overall"]["verified_coverage_pct"] >= 50
    s = log["7_passport_sharing"]
    assert s["same_hash"] and s["score"] == final["score"]

    # Reconciliation: canonical totals equal the generator's independent totals despite the
    # overlapping CSV export and the repeated upload (nothing double counted).
    a = Api(client, MERCHANT_A)
    t = a.get(FULL).json()["totals"]
    app_sale, ledger_sales, manual_sale = 85_000, 85_500 + 92_000 + 76_250, 64_000
    assert t["gross_revenue_millimes"] == EXPECTED["gross_cod_delivered_millimes"] + app_sale + ledger_sales + manual_sale
    assert t["refunds_millimes"] == EXPECTED["refunds_millimes"]
    assert t["delivery_fees_millimes"] == EXPECTED["fees_millimes"]
    assert t["cash_receipts_millimes"] == EXPECTED["settlement_total_millimes"] + app_sale + ledger_sales + manual_sale
    stamped_paid, ledger_expense = 762_600, 18_000
    assert t["operating_outflows_millimes"] == (EXPECTED["fst_paid_millimes"] + EXPECTED["ges_paid_millimes"]
                                               + stamped_paid + ledger_expense)
    assert t["documented_purchases_millimes"] == (EXPECTED["fst_invoiced_millimes"] + EXPECTED["ges_invoiced_millimes"]
                                                 + stamped_paid)
    # Pending app payment (120 TND) and own-account transfer (300 TND) are not revenue or receipts.
    assert t["pending_or_unreviewed_excluded_millimes"] == 120_000


def test_alembic_migration_matches_models(tmp_path, monkeypatch):
    from alembic import command
    from alembic.config import Config

    url = f"sqlite:///{(tmp_path / 'mig.db').as_posix()}"
    cfg = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    cfg.set_main_option("script_location", str(Path(__file__).resolve().parents[1] / "alembic"))
    cfg.set_main_option("sqlalchemy.url", url)
    command.upgrade(cfg, "head")
    command.check(cfg)  # raises if models and migrations diverge


def test_alembic_phase2_upgrade_preserves_existing_phase1_data(tmp_path):
    """Regression: SQLite batch mode rebuilds referenced tables (institutions, users); with real rows
    present, enforced foreign keys used to abort 0001 -> 0002 half-way. Data must survive intact."""
    import sqlite3

    from alembic import command
    from alembic.config import Config

    db_file = tmp_path / "mig_data.db"
    cfg = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    cfg.set_main_option("script_location", str(Path(__file__).resolve().parents[1] / "alembic"))
    cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db_file.as_posix()}")
    command.upgrade(cfg, "0001")
    con = sqlite3.connect(db_file)
    con.execute("INSERT INTO institutions (id, name, kind, simulated, created_at) "
                "VALUES (1, 'Inst', 'bank', 1, '2026-01-01')")
    con.execute("INSERT INTO users (id, email, password_hash, role, display_name, institution_id, created_at) "
                "VALUES (1, 'i@x.test', 'h', 'institution', 'Inst user', 1, '2026-01-01')")
    con.commit()
    con.close()
    command.upgrade(cfg, "head")
    command.check(cfg)
    con = sqlite3.connect(db_file)
    assert con.execute("SELECT name, verified FROM institutions").fetchall() == [("Inst", 1)]
    assert con.execute("SELECT institution_id, sponsor_id FROM users").fetchall() == [(1, None)]
    assert not con.execute("SELECT name FROM sqlite_master WHERE name LIKE '_alembic_tmp%'").fetchall()
    assert con.execute("PRAGMA foreign_key_check").fetchall() == []
    con.close()
