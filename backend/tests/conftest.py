"""Test configuration: isolated temporary SQLite DB and storage, mock extraction.

Environment variables are set before the app is imported so the app engine binds to
the temporary database. The real .env (Gemini key) is never needed for the suite."""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

_TMP = Path(tempfile.mkdtemp(prefix="inclusion-tests-"))
os.environ["DATABASE_URL"] = f"sqlite:///{(_TMP / 'test.db').as_posix()}"
os.environ["STORAGE_DIR"] = str(_TMP / "storage")
os.environ["EXTRACTION_PROVIDER"] = "mock"
os.environ["DEMO_MODE"] = "true"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import app.models  # noqa: E402,F401
from app.core.database import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.services.seed import seed_base  # noqa: E402
from app.services.seed_phase2 import seed_phase2  # noqa: E402
from app.services.seed_phase3 import seed_phase3  # noqa: E402

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


def reset_db() -> None:
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        seed_base(db)
        seed_phase2(db)
        seed_phase3(db)
        db.commit()


@pytest.fixture()
def fresh_db():
    reset_db()
    yield


@pytest.fixture()
def client(fresh_db):
    return TestClient(app)


@pytest.fixture()
def db():
    with SessionLocal() as s:
        yield s


class Api:
    def __init__(self, client: TestClient, email: str, password: str = "demo1234"):
        r = client.post("/api/v1/auth/login", json={"email": email, "password": password})
        assert r.status_code == 200, r.text
        self.c = client
        self.h = {"Authorization": f"Bearer {r.json()['access_token']}"}

    def get(self, path):
        return self.c.get(path, headers=self.h)

    def post(self, path, body=None, **kw):
        return self.c.post(path, json=body, headers=self.h, **kw)

    def put(self, path, body):
        return self.c.put(path, json=body, headers=self.h)

    def patch(self, path, body):
        return self.c.patch(path, json=body, headers=self.h)

    def delete(self, path):
        return self.c.delete(path, headers=self.h)

    def upload_bytes(self, name: str, content: bytes, source_kind: str):
        return self.post("/api/v1/imports/files", files={"file": (name, content)}, data={"source_kind": source_kind})

    def upload(self, name: str, source_kind: str):
        return self.upload_bytes(name, (FIXTURES / "uploads" / name).read_bytes(), source_kind)


MERCHANT_A = "merchant.a@demo.inclusion.test"
MERCHANT_B = "merchant.b@demo.inclusion.test"
MERCHANT_C = "merchant.c@demo.inclusion.test"
FARMER_D = "farmer.d@demo.inclusion.test"
INSTITUTION_A = "institution.a@demo.inclusion.test"
INSTITUTION_B = "institution.b@demo.inclusion.test"
REVIEWER = "reviewer@demo.inclusion.test"
