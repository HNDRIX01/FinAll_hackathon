"""Shared helpers for the Phase 2 tests (SYNTHETIC demo accounts from the Phase 2 seed)."""

from __future__ import annotations

import uuid

from conftest import Api

ANALYST = "analyst@demo.inclusion.test"
SPONSOR = "sponsor@demo.inclusion.test"
DEMO_ADMIN = "demo.admin@demo.inclusion.test"
INSTITUTION_C = "institution.c@demo.inclusion.test"  # unverified partner


def post_key(api: Api, path: str, body: dict, key: str | None = None):
    return api.c.post(path, json=body, headers={**api.h, "Idempotency-Key": key or uuid.uuid4().hex})


def recipients(api: Api) -> dict[str, int]:
    return {r["public_id"]: r["id"] for r in api.get("/api/v1/wallet/recipients").json()}


def pay(api: Api, recipient_id: int, amount: int, key: str | None = None, reference: str | None = None):
    body = {"recipient_id": recipient_id, "amount_millimes": amount}
    if reference:
        body["reference"] = reference
    return post_key(api, "/api/v1/wallet/transfers", body, key)


def advance(admin: Api, days: int = 0, months: int = 0) -> dict:
    r = admin.post("/api/v1/admin/demo/advance-clock", {"days": days, "months": months})
    assert r.status_code == 200, r.text
    return r.json()


def user_id(api: Api) -> int:
    return api.get("/api/v1/me").json()["id"]


def top_up(admin: Api, uid: int, amount: int):
    r = post_key(admin, "/api/v1/admin/demo/scenario/top-up", {"user_id": uid, "amount_millimes": amount})
    assert r.status_code == 201, r.text
    return r.json()


def walk(obj, path=""):
    """Yield (path, key, value) for every dict entry in a nested JSON structure."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield path, k, v
            yield from walk(v, f"{path}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from walk(v, f"{path}[{i}]")
