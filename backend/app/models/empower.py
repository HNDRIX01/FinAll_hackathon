"""Phase 3 (Empower): voice accounting drafts and the 30-day learning challenge.

Voice drafts hold the validated extraction until the user confirms entries; audio is never stored.
Learning tables pin a curriculum version per cycle; credited days are unique per enrollment and
Africa/Tunis local date, and per enrollment and lesson."""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import JSON, Boolean, Date, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.core.time import utcnow


class VoiceDraft(Base):
    __tablename__ = "voice_drafts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    merchant_id: Mapped[int] = mapped_column(ForeignKey("merchants.id"), index=True)
    status: Mapped[str] = mapped_column(String(20), default="open")  # open | confirmed | cancelled
    capture_date: Mapped[date] = mapped_column(Date)  # Africa/Tunis date sent to the model
    provider: Mapped[str] = mapped_column(String(60))
    audio_mime: Mapped[str] = mapped_column(String(40))
    audio_bytes: Mapped[int] = mapped_column(Integer)
    audio_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    transcript: Mapped[str | None] = mapped_column(Text, nullable=True)
    warnings: Mapped[list] = mapped_column(JSON, default=list)
    entries: Mapped[list] = mapped_column(JSON, default=list)  # validated drafts, each with a stable entry_id
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class LearningLesson(Base):
    __tablename__ = "learning_lessons"
    __table_args__ = (UniqueConstraint("code", "version"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(40), index=True)
    version: Mapped[str] = mapped_column(String(10))
    day: Mapped[int] = mapped_column(Integer)
    topic: Mapped[str] = mapped_column(String(40))
    content: Mapped[dict] = mapped_column(JSON)  # lesson / question / options / explanation per locale
    correct_option_id: Mapped[str] = mapped_column(String(10))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class LearningEnrollment(Base):
    __tablename__ = "learning_enrollments"
    __table_args__ = (UniqueConstraint("user_id", "campaign_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    campaign_id: Mapped[int] = mapped_column(ForeignKey("campaigns.id"))
    user_mission_id: Mapped[int | None] = mapped_column(ForeignKey("user_missions.id"), nullable=True)
    curriculum_version: Mapped[str] = mapped_column(String(10))
    status: Mapped[str] = mapped_column(String(20), default="active")  # active | completed
    enrolled_at: Mapped[datetime] = mapped_column(DateTime)
    enrolled_local_date: Mapped[date] = mapped_column(Date)
    completed_days: Mapped[int] = mapped_column(Integer, default=0)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class LearningAttempt(Base):
    __tablename__ = "learning_attempts"
    __table_args__ = (UniqueConstraint("user_id", "idempotency_key"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    enrollment_id: Mapped[int | None] = mapped_column(ForeignKey("learning_enrollments.id"), nullable=True)
    lesson_code: Mapped[str] = mapped_column(String(40))
    mode: Mapped[str] = mapped_column(String(10))  # daily | practice
    option_id: Mapped[str] = mapped_column(String(10))
    correct: Mapped[bool] = mapped_column(Boolean)
    local_date: Mapped[date] = mapped_column(Date)
    idempotency_key: Mapped[str | None] = mapped_column(String(80), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime)


class LearningCompletion(Base):
    __tablename__ = "learning_completions"
    __table_args__ = (UniqueConstraint("enrollment_id", "local_date"), UniqueConstraint("enrollment_id", "lesson_code"))

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    enrollment_id: Mapped[int] = mapped_column(ForeignKey("learning_enrollments.id"), index=True)
    lesson_code: Mapped[str] = mapped_column(String(40))
    day_index: Mapped[int] = mapped_column(Integer)
    local_date: Mapped[date] = mapped_column(Date)
    demo_seeded: Mapped[bool] = mapped_column(Boolean, default=False)
    note: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime)
