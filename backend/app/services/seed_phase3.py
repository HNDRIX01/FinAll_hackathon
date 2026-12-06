"""Phase 3 seed (idempotent, non-destructive): the 30 bilingual learning lessons. The learning campaign
and its mission template come from the Phase 2 catalog loop in seed_phase2."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.services.learn.challenge import seed_lessons


def seed_phase3(db: Session) -> dict:
    added = seed_lessons(db)
    return {"status": "seeded" if added else "already_seeded", "lessons_added": added}
