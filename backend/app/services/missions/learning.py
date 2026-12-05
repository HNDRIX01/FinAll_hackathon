"""Local lessons and quizzes. Points are issued once per lesson, only after a passed quiz,
through the ordinary mission engine (FINANCIAL_LITERACY, unique reward key). No score effect."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.audit import audit
from app.core.errors import NotFound, ValidationFailed
from app.models import LessonCompletion, RewardLedger, User
from app.services.missions import service as missions
from app.services.missions.catalog import LESSON_PASS_MIN_CORRECT, LESSONS


def lessons_out(db: Session, user: User) -> list[dict]:
    done = {c.lesson_code: c for c in db.scalars(select(LessonCompletion)
                                                 .where(LessonCompletion.user_id == user.id)).all()}
    tpl = missions.template_by_code(db, "FINANCIAL_LITERACY")
    return [{"code": x["code"], "title": x["title"], "minutes": x["minutes"], "body": x["body"],
             "quiz": [{"q": q["q"], "options": q["options"]} for q in x["quiz"]],  # answers stay server-side
             "completed": x["code"] in done,
             "completed_at": done[x["code"]].completed_at.isoformat() if x["code"] in done else None,
             "reward_points": tpl.reward_points, "score_effect": "None: lessons never change your assessment"}
            for x in LESSONS]


def complete(db: Session, *, user: User, code: str, answers: list[int], now: datetime) -> dict:
    lesson = next((x for x in LESSONS if x["code"] == code), None)
    if lesson is None:
        raise NotFound("Lesson not found")
    if len(answers) != len(lesson["quiz"]):
        raise ValidationFailed(f"Answer all {len(lesson['quiz'])} questions")
    correct = sum(1 for a, q in zip(answers, lesson["quiz"], strict=True) if a == q["answer"])
    wrong = [i for i, (a, q) in enumerate(zip(answers, lesson["quiz"], strict=True)) if a != q["answer"]]
    if correct < LESSON_PASS_MIN_CORRECT:
        return {"passed": False, "correct": correct, "total": len(lesson["quiz"]), "wrong_questions": wrong,
                "message": "Not quite. Read the lesson again and retry — there is no limit.", "points_awarded": 0}
    prior = db.scalar(select(LessonCompletion).where(LessonCompletion.user_id == user.id,
                                                     LessonCompletion.lesson_code == code))
    if prior:
        return {"passed": True, "correct": correct, "total": len(lesson["quiz"]), "wrong_questions": [],
                "message": "Lesson already completed. Points are given once per lesson.", "points_awarded": 0}
    db.add(LessonCompletion(user_id=user.id, lesson_code=code, correct_answers=correct, completed_at=now))
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        return {"passed": True, "correct": correct, "total": len(lesson["quiz"]), "wrong_questions": [],
                "message": "Lesson already completed. Points are given once per lesson.", "points_awarded": 0}
    tpl = missions.template_by_code(db, "FINANCIAL_LITERACY")
    um = missions.enroll(db, user=user, template=tpl, now=now, period_key=f"lesson:{code}", automatic=True)
    missions.complete(db, um, tpl, now)
    audit(db, actor_user_id=user.id, action="learn.lesson_completed", entity_type="lesson", entity_id=code)
    entry = db.scalar(select(RewardLedger).where(RewardLedger.issue_key == f"um:{um.id}:points"))
    issued = entry is not None and entry.status == "issued"
    return {"passed": True, "correct": correct, "total": len(lesson["quiz"]), "wrong_questions": [],
            "message": "Well done! Lesson complete." if issued
            else "Well done! Lesson complete. The points budget for lessons is used up, so no points this time.",
            "points_awarded": tpl.reward_points if issued else 0}
