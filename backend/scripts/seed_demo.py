"""Seed SYNTHETIC demo data.

    python scripts/seed_demo.py            # Phase 1 base + Phase 2 + Phase 3 seeds (merchant A history starts empty)
    python scripts/seed_demo.py --golden   # both seeds + run the full golden path for merchant A

All seeds are idempotent and non-destructive: re-running only adds what is missing.

Run `alembic upgrade head` first (or use --create-all for a throwaway SQLite DB)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.database import Base, SessionLocal, engine  # noqa: E402
from app.services.seed import seed_base  # noqa: E402
from app.services.seed_phase2 import seed_phase2  # noqa: E402
from app.services.seed_phase3 import seed_phase3  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--golden", action="store_true", help="also run the golden path for merchant A via the API")
    ap.add_argument("--create-all", action="store_true", help="create tables without Alembic (throwaway DBs)")
    args = ap.parse_args()
    if args.create_all:
        import app.models  # noqa: F401

        Base.metadata.create_all(engine)
    with SessionLocal() as db:
        result = seed_base(db)
        db.commit()
        phase2 = seed_phase2(db)
        db.commit()
        phase3 = seed_phase3(db)
        db.commit()
    print(json.dumps({"phase1": result, "phase2": phase2, "phase3": phase3}))
    if args.golden:
        from scripts.golden_path import run_golden_path

        run_golden_path(verbose=True)


if __name__ == "__main__":
    main()
