"""FastAPI dependencies: authenticated actor, role checks. Identity is always derived
server-side from the token, never from client-supplied merchant ids."""

from __future__ import annotations

from dataclasses import dataclass

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import decode_access_token
from app.models import User

_bearer = HTTPBearer(auto_error=False)


@dataclass
class Actor:
    user: User

    @property
    def id(self) -> int:
        return self.user.id

    @property
    def role(self) -> str:
        return self.user.role

    @property
    def merchant_id(self) -> int | None:
        return self.user.merchant_id

    @property
    def institution_id(self) -> int | None:
        return self.user.institution_id


def get_actor(
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> Actor:
    if creds is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Authentication required")
    try:
        payload = decode_access_token(creds.credentials)
    except jwt.PyJWTError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token") from None
    user = db.get(User, int(payload["sub"]))
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Unknown user")
    return Actor(user=user)


def require_merchant(actor: Actor = Depends(get_actor)) -> Actor:
    if actor.role != "merchant" or actor.merchant_id is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Merchant account required")
    return actor


def require_institution(actor: Actor = Depends(get_actor)) -> Actor:
    if actor.role != "institution" or actor.institution_id is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Institution account required")
    return actor


def require_merchant_or_reviewer(actor: Actor = Depends(get_actor)) -> Actor:
    if actor.role not in ("merchant", "reviewer"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Merchant or reviewer account required")
    return actor


# ------------------------------------------------------------------ Phase 2 roles
def require_analyst(actor: Actor = Depends(get_actor)) -> Actor:
    """Financial analyst/admin. The role alone does not open applicant data: each applicant-level
    endpoint additionally requires an active, purpose-bound access case."""
    if actor.role != "analyst":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Financial analyst account required")
    return actor


def require_sponsor(actor: Actor = Depends(get_actor)) -> Actor:
    """Campaign manager bound to one sponsor. Never grants access to financial assessments."""
    if actor.role != "sponsor" or actor.user.sponsor_id is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Sponsor campaign manager account required")
    return actor


def require_demo_admin(actor: Actor = Depends(get_actor)) -> Actor:
    """Demo operator for the demo clock and scenario actions (demo mode only)."""
    if actor.role != "demo_admin":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Demo operator account required")
    return actor
