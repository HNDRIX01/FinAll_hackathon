"""Audit logging. Metadata must never contain secrets or raw document content."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import AuditEvent


def audit(
    db: Session,
    *,
    actor_user_id: int | None,
    action: str,
    entity_type: str,
    entity_id: object,
    merchant_id: int | None = None,
    meta: dict | None = None,
) -> AuditEvent:
    ev = AuditEvent(
        actor_user_id=actor_user_id,
        merchant_id=merchant_id,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id),
        meta=meta or {},
    )
    db.add(ev)
    return ev
