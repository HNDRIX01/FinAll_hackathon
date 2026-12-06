"""Ordinary-user money history, record detail, original documents and correction requests (D40).

Merchant-only and ownership-checked: every route derives the merchant from the token and refuses
records of other merchants with 404. Nothing here changes amounts, evidence or scores; a correction
request only opens a low-severity review item for a reviewer."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, Query
from fastapi.responses import FileResponse
from pydantic import Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.base import InModel
from app.core.audit import audit
from app.core.config import get_settings
from app.core.database import get_db
from app.core.deps import Actor, require_merchant
from app.core.errors import Conflict, NotFound
from app.models import CanonicalEvent, Document, ReviewFlag
from app.services import history as history_service
from app.services.evidence.flags import raise_flag

router = APIRouter()


@router.get("/history")
def history(view: Literal["all", "in", "out", "documents", "savings"] = "all",
            q: str | None = Query(None, max_length=80),
            date_from: date | None = Query(None, alias="from"), date_to: date | None = Query(None, alias="to"),
            batch: int | None = None, offset: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=200),
            actor: Actor = Depends(require_merchant), db: Session = Depends(get_db)) -> dict:
    return history_service.list_history(db, actor.merchant_id, actor.id, view=view, q=q, date_from=date_from,
                                        date_to=date_to, batch_id=batch, offset=offset, limit=limit)


@router.get("/history/{event_id}")
def history_detail(event_id: int, actor: Actor = Depends(require_merchant), db: Session = Depends(get_db)) -> dict:
    return history_service.history_detail(db, actor.merchant_id, event_id)


class CorrectionIn(InModel):
    message: str = Field(min_length=3, max_length=300)


@router.post("/history/{event_id}/correction", status_code=201)
def request_correction(event_id: int, body: CorrectionIn, actor: Actor = Depends(require_merchant),
                       db: Session = Depends(get_db)) -> dict:
    e = db.get(CanonicalEvent, event_id)
    if e is None or e.merchant_id != actor.merchant_id:
        raise NotFound("Record not found")
    mine = [f for f in db.scalars(select(ReviewFlag).where(ReviewFlag.merchant_id == actor.merchant_id,
                                                          ReviewFlag.rule_code == history_service.CORRECTION_RULE))
            .all() if event_id in (f.event_ids or [])]
    if any(f.status == "open" for f in mine):
        raise Conflict("You already asked for a correction of this record; a reviewer will look at it",
                       code="correction_already_requested")
    flag = raise_flag(db, merchant_id=actor.merchant_id, rule_code=history_service.CORRECTION_RULE,
                      explanation=f"The account holder asked for a correction: {body.message.strip()}",
                      dedup_key=f"CORRECTION:{event_id}:{len(mine) + 1}", event_ids=[event_id],
                      details={"message": body.message.strip()})
    audit(db, actor_user_id=actor.id, action="history.correction_requested", entity_type="canonical_event",
          entity_id=event_id, merchant_id=actor.merchant_id, meta={"flag_id": flag.id})
    db.commit()
    return {"flag_id": flag.id, "status": flag.status}


@router.get("/documents/{document_id}/file")
def document_file(document_id: int, actor: Actor = Depends(require_merchant), db: Session = Depends(get_db)):
    doc = db.get(Document, document_id)
    if doc is None or doc.merchant_id != actor.merchant_id:
        raise NotFound("Document not found")
    root = Path(get_settings().storage_dir).resolve()
    path = (root / doc.storage_key).resolve()
    if root not in path.parents or not path.is_file():
        raise NotFound("The original file is no longer stored")
    audit(db, actor_user_id=actor.id, action="document.viewed", entity_type="document", entity_id=doc.id,
          merchant_id=actor.merchant_id)
    db.commit()
    return FileResponse(path, media_type=doc.mime_type, filename=doc.original_filename,
                        content_disposition_type="inline",
                        headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store"})
