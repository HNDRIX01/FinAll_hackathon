from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.base import InModel
from app.core.audit import audit
from app.core.config import get_settings
from app.core.database import get_db
from app.core.deps import Actor, get_actor
from app.core.security import create_access_token, verify_password
from app.models import Institution, Merchant, User

router = APIRouter()


class LoginIn(InModel):
    email: str
    password: str


@router.get("/health")
def health(db: Session = Depends(get_db)) -> dict:
    db.execute(select(1))
    s = get_settings()
    return {"status": "ok", "app": s.app_name, "demo_mode": s.demo_mode,
            "extraction_provider": s.extraction_provider, "database": s.database_url.split(":")[0]}


@router.post("/auth/login")
def login(body: LoginIn, db: Session = Depends(get_db)) -> dict:
    user = db.scalar(select(User).where(User.email == body.email.strip().lower()))
    if user is None or not verify_password(body.password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid credentials")
    audit(db, actor_user_id=user.id, action="auth.login", entity_type="user", entity_id=user.id,
          merchant_id=user.merchant_id)
    db.commit()
    return {"access_token": create_access_token(user.id, user.role), "token_type": "bearer", "role": user.role}


@router.get("/me")
def me(actor: Actor = Depends(get_actor), db: Session = Depends(get_db)) -> dict:
    u = actor.user
    out = {"id": u.id, "email": u.email, "role": u.role, "display_name": u.display_name}
    if u.merchant_id:
        m = db.get(Merchant, u.merchant_id)
        out["merchant"] = {"id": m.id, "public_ref": m.public_ref, "display_name": m.display_name,
                           "sector": m.sector, "is_seasonal": m.is_seasonal, "timezone": m.timezone,
                           "expenses_complete_reviewed": m.expenses_complete_reviewed,
                           "obligations_complete_reviewed": m.obligations_complete_reviewed,
                           "completeness_note": m.completeness_note, "simulated": m.simulated}
    if u.institution_id:
        i = db.get(Institution, u.institution_id)
        out["institution"] = {"id": i.id, "name": i.name, "kind": i.kind, "simulated": i.simulated}
    return out
