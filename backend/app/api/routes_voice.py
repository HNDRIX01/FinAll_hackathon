"""Voice accounting for the ordinary user (Phase 3, D42–D44). Owner-only: every draft route checks that the
draft belongs to the authenticated user. Audio is validated, sent inline to the configured AI provider and
discarded; nothing is posted before the user confirms selected entries."""

from __future__ import annotations

from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, File, UploadFile
from pydantic import Field
from sqlalchemy.orm import Session

from app.api.base import InModel
from app.core.config import get_settings
from app.core.database import get_db
from app.core.deps import Actor, require_merchant
from app.core.time import utcnow
from app.services.voice import service
from app.services.voice.extractor import get_voice_extractor

router = APIRouter()


@router.post("/voice/extract", status_code=201)
async def extract(audio: UploadFile = File(...), actor: Actor = Depends(require_merchant),
                  db: Session = Depends(get_db)) -> dict:
    content = await audio.read(get_settings().voice_max_bytes + 1)
    draft = service.create_draft(db, user=actor.user, content=content, extractor=get_voice_extractor(), now=utcnow())
    db.commit()
    return service.draft_out(db, draft)


@router.get("/voice/drafts")
def drafts(actor: Actor = Depends(require_merchant), db: Session = Depends(get_db)) -> list[dict]:
    return service.list_open(db, actor.user)


@router.get("/voice/drafts/{draft_id}")
def draft(draft_id: int, actor: Actor = Depends(require_merchant), db: Session = Depends(get_db)) -> dict:
    return service.draft_out(db, service.get_owned(db, actor.user, draft_id))


class EntryEdit(InModel):
    entry_id: str = Field(min_length=1, max_length=20)
    description: str | None = Field(None, min_length=1, max_length=200)
    kind: Literal["sale", "purchase", "expense", "supplier_payment", "customer_payment", "deposit", "loan",
                  "transfer", "savings", "other"] | None = None
    direction: Literal["in", "out"] | None = None
    amount_millimes: int | None = Field(None, ge=1, le=100_000_000)
    paid_millimes: int | None = Field(None, ge=0, le=100_000_000)
    outstanding_millimes: int | None = Field(None, ge=0, le=100_000_000)
    event_date: date | None = None
    payment_status: Literal["paid", "unpaid", "partial", "not_applicable"] | None = None
    counterparty: str | None = Field(None, max_length=120)
    amount_confirmed: bool | None = None
    date_confirmed: bool | None = None
    link_obligation_id: int | None = None


class ConfirmIn(InModel):
    idempotency_key: str = Field(min_length=8, max_length=80)
    selected: list[str] = Field(default_factory=list, max_length=12)
    removed: list[str] = Field(default_factory=list, max_length=12)
    edits: list[EntryEdit] = Field(default_factory=list, max_length=12)


@router.post("/voice/drafts/{draft_id}/confirm")
def confirm(draft_id: int, body: ConfirmIn, actor: Actor = Depends(require_merchant),
            db: Session = Depends(get_db)) -> dict:
    edits = []
    for e in body.edits:
        d = e.model_dump(exclude_unset=True)
        if "event_date" in d and d["event_date"] is not None:
            d["event_date"] = d["event_date"].isoformat()
        edits.append(d)
    out = service.confirm(db, user=actor.user, draft_id=draft_id, edits=edits, selected=body.selected,
                          removed=body.removed, idempotency_key=body.idempotency_key, now=utcnow())
    db.commit()
    return out


@router.delete("/voice/drafts/{draft_id}")
def cancel(draft_id: int, actor: Actor = Depends(require_merchant), db: Session = Depends(get_db)) -> dict:
    out = service.cancel(db, user=actor.user, draft_id=draft_id, now=utcnow())
    db.commit()
    return out
