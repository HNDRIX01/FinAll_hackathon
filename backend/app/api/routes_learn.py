"""30-day learning challenge for the ordinary user (Phase 3, D45). Grading, day rules, XP and the one-time
reward are enforced server-side; answer keys are never sent before an answer."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import Field
from sqlalchemy.orm import Session

from app.api.base import InModel
from app.core.database import get_db
from app.core.deps import Actor, require_merchant
from app.services.learn import challenge
from app.services.wallet import clock

router = APIRouter()


@router.get("/learn/today")
def today(actor: Actor = Depends(require_merchant), db: Session = Depends(get_db)) -> dict:
    out = challenge.today(db, actor.user, clock.now(db))
    db.commit()
    return out


@router.post("/learn/enroll")
def enroll(actor: Actor = Depends(require_merchant), db: Session = Depends(get_db)) -> dict:
    out = challenge.enroll(db, actor.user, clock.now(db))
    db.commit()
    return out


class AnswerIn(InModel):
    lesson_code: str = Field(min_length=1, max_length=40)
    option_id: str = Field(min_length=1, max_length=10)
    idempotency_key: str | None = Field(None, max_length=80)


@router.post("/learn/answer")
def answer(body: AnswerIn, actor: Actor = Depends(require_merchant), db: Session = Depends(get_db)) -> dict:
    out = challenge.answer(db, actor.user, clock.now(db), lesson_code=body.lesson_code, option_id=body.option_id,
                           idempotency_key=body.idempotency_key)
    db.commit()
    return out


@router.get("/learn/progress")
def progress(actor: Actor = Depends(require_merchant), db: Session = Depends(get_db)) -> dict:
    return challenge.progress(db, actor.user, clock.now(db))


@router.get("/learn/practice")
def practice_list(actor: Actor = Depends(require_merchant), db: Session = Depends(get_db)) -> list[dict]:
    return challenge.practice_list(db)


@router.get("/learn/practice/{code}")
def practice_question(code: str, actor: Actor = Depends(require_merchant), db: Session = Depends(get_db)) -> dict:
    return challenge.practice_question(db, code)


class PracticeIn(InModel):
    option_id: str = Field(min_length=1, max_length=10)


@router.post("/learn/practice/{code}/answer")
def practice_answer(code: str, body: PracticeIn, actor: Actor = Depends(require_merchant),
                    db: Session = Depends(get_db)) -> dict:
    out = challenge.practice_answer(db, actor.user, clock.now(db), code=code, option_id=body.option_id)
    db.commit()
    return out
