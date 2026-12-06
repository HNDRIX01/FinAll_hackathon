"""30-day financial learning challenge (Phase 3, D45/D46).

Rules enforced here, never in the browser:
* One credited lesson per Africa/Tunis calendar date (Phase 2 demo clock, which only the demo operator can
  move, only in demo mode). The question is fixed by the number of credited days, so clicking, refreshing or
  parallel calls cannot skip ahead or credit twice (unique completion per enrollment+date and +lesson).
* Answer keys and explanations never leave the server before an answer. A wrong answer can be retried;
  progress and earlier rewards are never lost. Missing a day keeps progress (no reset, no backdating).
* 10 points (XP) per credited day through the existing points ledger (unique issue key). Badges at 7, 14 and
  21 days are non-cash. At 30 distinct days the existing mission engine grants the one-time 5 DT simulated
  sponsor reward with its budget reservation and unique key; if unfunded it is recorded as such, never paid
  twice, and retried when funding exists.
* Learning never feeds the financial assessment, evidence confidence or any mission besides its own.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from pathlib import Path

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.audit import audit
from app.core.config import get_settings
from app.core.errors import Conflict, Forbidden, NotFound, ValidationFailed
from app.models import (
    Campaign,
    LearningAttempt,
    LearningCompletion,
    LearningEnrollment,
    LearningLesson,
    MissionTemplate,
    RewardLedger,
    User,
    UserMission,
)
from app.services.missions import rewards
from app.services.missions import service as missions
from app.services.wallet import clock

SEED_PATH = Path(__file__).resolve().parents[2] / "data" / "learning_seed_v1.json"
CURRICULUM_VERSION = "v1"
LOCALES = ("fr", "ar-TN")
CAMPAIGN_CODE = "DEMO-LEARN30"
TEMPLATE_CODE = "LEARN_30_DAY"
XP_PER_DAY = 10
MILESTONES = (7, 14, 21)
TOTAL_DAYS = 30
REWARD_MILLIMES = 5000
DEMO_MAX_SEEDED_DAYS = TOTAL_DAYS - 1


# ------------------------------------------------------------------ seed
def load_seed(path: Path = SEED_PATH) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    lessons = data["lessons"]
    if len(lessons) != TOTAL_DAYS or sorted(x["day"] for x in lessons) != list(range(1, TOTAL_DAYS + 1)):
        raise ValueError("The learning seed must hold exactly one lesson for each day 1..30")
    for x in lessons:
        ids = [o["id"] for o in x["options"]]
        if len(ids) != 3 or len(set(ids)) != 3 or x["correct_option_id"] not in ids:
            raise ValueError(f"Lesson {x['id']}: three distinct options and a valid correct option are required")
        for part in ("lesson", "question", "explanation"):
            if any(not str(x[part].get(loc, "")).strip() for loc in LOCALES):
                raise ValueError(f"Lesson {x['id']}: {part} missing a locale")
        if any(not str(o.get(loc, "")).strip() for o in x["options"] for loc in LOCALES):
            raise ValueError(f"Lesson {x['id']}: option text missing a locale")
    return data


def seed_lessons(db: Session) -> int:
    """Idempotent: adds lessons of the seed version that are not stored yet; never edits stored ones."""
    data = load_seed()
    version = data["version"]
    have = set(db.scalars(select(LearningLesson.code).where(LearningLesson.version == version)).all())
    added = 0
    for x in data["lessons"]:
        if x["id"] in have:
            continue
        db.add(LearningLesson(code=x["id"], version=version, day=x["day"], topic=x["topic"],
                              content={"lesson": x["lesson"], "question": x["question"], "options": x["options"],
                                       "explanation": x["explanation"]},
                              correct_option_id=x["correct_option_id"]))
        added += 1
    db.flush()
    return added


# ------------------------------------------------------------------ helpers
def _lessons(db: Session, version: str) -> list[LearningLesson]:
    rows = list(db.scalars(select(LearningLesson).where(LearningLesson.version == version)
                           .order_by(LearningLesson.day)).all())
    if len(rows) != TOTAL_DAYS:
        raise NotFound("The learning lessons are not installed; run the demo seed")
    return rows


def _lesson(db: Session, code: str, version: str = CURRICULUM_VERSION) -> LearningLesson:
    row = db.scalar(select(LearningLesson).where(LearningLesson.code == code, LearningLesson.version == version))
    if row is None:
        raise NotFound("Lesson not found")
    return row


def public_lesson(row: LearningLesson) -> dict:
    """What the browser may see before answering: no correct option, no explanation."""
    c = row.content
    return {"code": row.code, "day": row.day, "topic": row.topic, "lesson": c["lesson"], "question": c["question"],
            "options": [{"id": o["id"], **{loc: o[loc] for loc in LOCALES}} for o in c["options"]]}


def _campaign(db: Session) -> Campaign | None:
    return db.scalar(select(Campaign).where(Campaign.code == CAMPAIGN_CODE))


def _template(db: Session) -> MissionTemplate:
    return missions.template_by_code(db, TEMPLATE_CODE)


def enrollment_for(db: Session, user_id: int) -> LearningEnrollment | None:
    c = _campaign(db)
    if c is None:
        return None
    return db.scalar(select(LearningEnrollment).where(LearningEnrollment.user_id == user_id,
                                                      LearningEnrollment.campaign_id == c.id))


def _reward_entry(db: Session, e: LearningEnrollment) -> RewardLedger | None:
    if e.user_mission_id is None:
        return None
    return db.scalar(select(RewardLedger).where(RewardLedger.issue_key == f"um:{e.user_mission_id}:cash"))


def _xp_total(db: Session, e: LearningEnrollment) -> int:
    return int(db.scalar(select(func.coalesce(func.sum(RewardLedger.points), 0)).where(
        RewardLedger.issue_key.like(f"learn30:{e.id}:day:%"), RewardLedger.status == "issued")) or 0)


def terms(db: Session, now: datetime) -> dict:
    c = _campaign(db)
    funded = bool(c and rewards.campaign_live(c, now) and rewards.remaining_cash(c) >= REWARD_MILLIMES)
    return {"total_days": TOTAL_DAYS, "xp_per_day": XP_PER_DAY, "milestones": list(MILESTONES),
            "reward_millimes": REWARD_MILLIMES, "campaign": c.name if c else None,
            "running": bool(c and rewards.campaign_live(c, now)), "funding_available": funded,
            "simulated": True,
            "rules": ["One credited lesson per day (Tunis time). Wrong answers can be retried.",
                      "Missing a day keeps your progress; the challenge just takes longer.",
                      "No purchase, deposit or loan is needed. Points and rewards never change any "
                      "financial assessment.",
                      "The 5 DT reward is simulated sponsor money, paid once, only if the campaign budget is funded."]}


def _reward_out(entry: RewardLedger | None) -> dict | None:
    if entry is None:
        return None
    return {"status": entry.status, "cash_millimes": entry.cash_millimes, "reason": entry.reason,
            "issued_at": entry.issued_at.isoformat(timespec="seconds") + "Z" if entry.issued_at else None,
            "simulated": True}


def _retry_unfunded(db: Session, e: LearningEnrollment, now: datetime) -> None:
    """Earned but unfunded -> pay once funding exists (same ledger entry, so never twice)."""
    entry = _reward_entry(db, e)
    c = _campaign(db)
    if entry is None or entry.status != "unfunded" or not rewards.campaign_live(c, now):
        return
    res = db.execute(update(Campaign)
                     .where(Campaign.id == c.id, Campaign.budget_cash_millimes - Campaign.reserved_cash_millimes
                            - Campaign.issued_cash_millimes >= entry.cash_millimes)
                     .values(reserved_cash_millimes=Campaign.reserved_cash_millimes + entry.cash_millimes)
                     .execution_options(synchronize_session=False))
    db.expire(c)
    if res.rowcount == 1:
        entry.status, entry.reason = "pending", "Funding became available"
        rewards._payout(db, entry, c, now)  # noqa: SLF001 - same module family, shared payout path
        audit(db, actor_user_id=None, action="learn.reward_retry", entity_type="reward_ledger", entity_id=entry.id,
              meta={"status": entry.status})


def _state(db: Session, e: LearningEnrollment, now: datetime) -> dict:
    local = clock.local_date(now)
    done_today = db.scalar(select(LearningCompletion.id).where(LearningCompletion.enrollment_id == e.id,
                                                               LearningCompletion.local_date == local)) is not None
    lesson = None
    state = "finished" if e.status == "completed" else ("done_today" if done_today else "ready")
    if state == "ready":
        lesson = public_lesson(_lessons(db, e.curriculum_version)[e.completed_days])
    tries = 0
    if lesson:
        tries = db.scalar(select(func.count(LearningAttempt.id)).where(
            LearningAttempt.enrollment_id == e.id, LearningAttempt.lesson_code == lesson["code"],
            LearningAttempt.local_date == local, LearningAttempt.mode == "daily")) or 0
    return {"enrolled": True, "state": state, "local_date": local.isoformat(), "completed_days": e.completed_days,
            "total_days": TOTAL_DAYS, "lesson": lesson, "tries_today": tries,
            "milestones": [{"days": d, "reached": e.completed_days >= d} for d in (*MILESTONES, TOTAL_DAYS)],
            "xp_total": _xp_total(db, e), "reward": _reward_out(_reward_entry(db, e)),
            "terms": terms(db, now)}


# ------------------------------------------------------------------ API services
def today(db: Session, user: User, now: datetime) -> dict:
    e = enrollment_for(db, user.id)
    if e is None:
        return {"enrolled": False, "state": "not_enrolled", "completed_days": 0, "total_days": TOTAL_DAYS,
                "terms": terms(db, now)}
    _retry_unfunded(db, e, now)
    return _state(db, e, now)


def enroll(db: Session, user: User, now: datetime) -> dict:
    existing = enrollment_for(db, user.id)
    if existing is not None:
        return _state(db, existing, now)
    c = _campaign(db)
    if c is None or not rewards.campaign_live(c, now):
        raise Conflict("The learning challenge is not running right now", code="campaign_inactive")
    tpl = _template(db)
    um = missions.enroll(db, user=user, template=tpl, now=now, period_key="cycle:1", automatic=True)
    e = LearningEnrollment(user_id=user.id, campaign_id=c.id, user_mission_id=um.id,
                           curriculum_version=CURRICULUM_VERSION, status="active", enrolled_at=now,
                           enrolled_local_date=clock.local_date(now), completed_days=0)
    db.add(e)
    try:
        db.flush()
    except IntegrityError:  # parallel enroll: the other request won
        db.rollback()
        return _state(db, enrollment_for(db, user.id), now)
    audit(db, actor_user_id=user.id, action="learn.enrolled", entity_type="learning_enrollment", entity_id=e.id,
          meta={"campaign": CAMPAIGN_CODE, "version": CURRICULUM_VERSION})
    return _state(db, e, now)


def _feedback(row: LearningLesson, correct: bool) -> dict:
    c = row.content
    # A wrong answer gets the lesson as a hint (so the retry is a real second try); a right one gets the
    # full explanation.
    return {"correct": correct, "explanation": c["explanation"] if correct else None,
            "hint": None if correct else c["lesson"]}


def answer(db: Session, user: User, now: datetime, *, lesson_code: str, option_id: str,
           idempotency_key: str | None) -> dict:
    e = enrollment_for(db, user.id)
    if e is None:
        raise Conflict("Start the challenge first", code="not_enrolled")
    if idempotency_key:
        prior = db.scalar(select(LearningAttempt).where(LearningAttempt.user_id == user.id,
                                                        LearningAttempt.idempotency_key == idempotency_key))
        if prior is not None:
            return {**_feedback(_lesson(db, prior.lesson_code, e.curriculum_version), prior.correct),
                    "replayed": True, "xp_awarded": 0, **_state(db, e, now)}
    if e.status == "completed":
        raise Conflict("You finished the challenge. Practice lessons are still open.", code="challenge_finished")
    local = clock.local_date(now)
    if db.scalar(select(LearningCompletion.id).where(LearningCompletion.enrollment_id == e.id,
                                                     LearningCompletion.local_date == local)) is not None:
        return {"correct": None, "already_done_today": True, "xp_awarded": 0, **_state(db, e, now)}
    lessons = _lessons(db, e.curriculum_version)
    expected = lessons[e.completed_days]
    if lesson_code != expected.code:
        raise Conflict("This is not today's question. Reload the page.", code="wrong_lesson")
    if option_id not in {o["id"] for o in expected.content["options"]}:
        raise ValidationFailed("Choose one of the three answers")
    correct = option_id == expected.correct_option_id
    day = e.completed_days + 1
    xp = 0
    milestone = None
    if correct:
        db.add(LearningCompletion(enrollment_id=e.id, lesson_code=expected.code, day_index=day, local_date=local,
                                  created_at=now))
        try:
            db.flush()
        except IntegrityError:  # a parallel request credited today first
            db.rollback()
            return {"correct": None, "already_done_today": True, "xp_awarded": 0,
                    **_state(db, enrollment_for(db, user.id), now)}
        res = db.execute(update(LearningEnrollment)
                         .where(LearningEnrollment.id == e.id, LearningEnrollment.completed_days == day - 1)
                         .values(completed_days=day).execution_options(synchronize_session=False))
        if res.rowcount != 1:
            db.rollback()
            return {"correct": None, "already_done_today": True, "xp_awarded": 0,
                    **_state(db, enrollment_for(db, user.id), now)}
        db.refresh(e)
        xp = _credit_day(db, e, day, now, title=f"Daily lesson, day {day}")
        milestone = day if day in MILESTONES else None
    db.add(LearningAttempt(user_id=user.id, enrollment_id=e.id, lesson_code=expected.code, mode="daily",
                           option_id=option_id, correct=correct, local_date=local,
                           idempotency_key=idempotency_key, created_at=now))
    db.flush()
    if correct:
        audit(db, actor_user_id=user.id, action="learn.day_completed", entity_type="learning_enrollment",
              entity_id=e.id, meta={"day": day, "lesson": expected.code, "milestone": milestone})
    return {**_feedback(expected, correct), "replayed": False, "xp_awarded": xp, "milestone": milestone,
            "finished": e.status == "completed", **_state(db, e, now)}


def _credit_day(db: Session, e: LearningEnrollment, day: int, now: datetime, *, title: str) -> int:
    """XP for one credited day, mission progress, and the one-time payout at day 30."""
    c = _campaign(db)
    entry = rewards.issue_points(db, user_id=e.user_id, campaign=c, user_mission_id=e.user_mission_id,
                                 key=f"learn30:{e.id}:day:{day}", points=XP_PER_DAY, title=title, now=now,
                                 reason="Daily learning; never changes any financial assessment")
    um = db.get(UserMission, e.user_mission_id) if e.user_mission_id else None
    if um is not None:
        um.progress_count = e.completed_days
        if um.status in missions.ACTIVE:
            um.status = "in_progress"
    if e.completed_days >= TOTAL_DAYS and e.status != "completed":
        e.status, e.completed_at = "completed", now
        if um is not None and um.status in missions.ACTIVE:
            missions.complete(db, um, _template(db), now)  # grant_cash: unique key um:<id>:cash
    db.flush()
    return XP_PER_DAY if entry.status == "issued" else 0


def progress(db: Session, user: User, now: datetime) -> dict:
    e = enrollment_for(db, user.id)
    if e is None:
        return {"enrolled": False, "completed_days": 0, "total_days": TOTAL_DAYS, "xp_total": 0,
                "badges": [{"days": d, "earned": False} for d in (*MILESTONES, TOTAL_DAYS)], "reward": None}
    return {"enrolled": True, "completed_days": e.completed_days, "total_days": TOTAL_DAYS,
            "status": e.status, "xp_total": _xp_total(db, e),
            "badges": [{"days": d, "earned": e.completed_days >= d} for d in (*MILESTONES, TOTAL_DAYS)],
            "reward": _reward_out(_reward_entry(db, e))}


def practice_list(db: Session) -> list[dict]:
    return [{"code": r.code, "day": r.day, "topic": r.topic, "question": r.content["question"]}
            for r in _lessons(db, CURRICULUM_VERSION)]


def practice_question(db: Session, code: str) -> dict:
    return public_lesson(_lesson(db, code))


def practice_answer(db: Session, user: User, now: datetime, *, code: str, option_id: str) -> dict:
    row = _lesson(db, code)
    if option_id not in {o["id"] for o in row.content["options"]}:
        raise ValidationFailed("Choose one of the three answers")
    correct = option_id == row.correct_option_id
    db.add(LearningAttempt(user_id=user.id, enrollment_id=None, lesson_code=code, mode="practice",
                           option_id=option_id, correct=correct, local_date=clock.local_date(now), created_at=now))
    db.flush()
    return {**_feedback(row, correct), "practice": True, "xp_awarded": 0}


# ------------------------------------------------------------------ demo operator
def demo_seed_progress(db: Session, *, actor_user_id: int, user: User, days: int, now: datetime) -> dict:
    """Restricted demo shortcut (D46): fill missing earlier days, at most 29, so the 30th is answered live."""
    if not get_settings().demo_mode:
        raise Forbidden("Learning demo progress is disabled outside synthetic demo mode")
    if not 1 <= days <= DEMO_MAX_SEEDED_DAYS:
        raise ValidationFailed(f"Seed between 1 and {DEMO_MAX_SEEDED_DAYS} days; the last day is answered in the app")
    if user.role != "merchant":
        raise ValidationFailed("Only ordinary user accounts take the learning challenge")
    e = enrollment_for(db, user.id)
    if e is None:
        enroll(db, user, now)
        e = enrollment_for(db, user.id)
    if e.completed_days >= days:
        return {**_state(db, e, now), "seeded": 0}
    local = clock.local_date(now)
    used = set(db.scalars(select(LearningCompletion.local_date).where(LearningCompletion.enrollment_id == e.id)))
    lessons = _lessons(db, e.curriculum_version)
    seeded = 0
    d = local
    for day in range(e.completed_days + 1, days + 1):
        d = d - timedelta(days=1)
        while d in used:
            d = d - timedelta(days=1)
        used.add(d)
        db.add(LearningCompletion(enrollment_id=e.id, lesson_code=lessons[day - 1].code, day_index=day,
                                  local_date=d, demo_seeded=True, note="Demo-seeded by the demo operator",
                                  created_at=now))
        e.completed_days = day
        db.flush()
        _credit_day(db, e, day, now, title=f"Daily lesson, day {day} (demo seed)")
        seeded += 1
    if e.enrolled_local_date > d:
        e.enrolled_local_date = d
    audit(db, actor_user_id=actor_user_id, action="demo.learning_progress_seeded", entity_type="learning_enrollment",
          entity_id=e.id, meta={"user_id": user.id, "days": days, "seeded": seeded})
    db.flush()
    return {**_state(db, e, now), "seeded": seeded}
