"""FastAPI application entry point: `uvicorn app.main:app --reload` from backend/."""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import (
    routes_access,
    routes_admin,
    routes_auth,
    routes_history,
    routes_ingest,
    routes_learn,
    routes_missions,
    routes_passports,
    routes_records,
    routes_savings,
    routes_voice,
    routes_wallet,
)
from app.core.config import get_settings
from app.core.errors import DomainError

settings = get_settings()
app = FastAPI(
    title="Inclusion API (working name; formerly BASMA) — Phase 2 synthetic demo",
    version="0.2.0",
    description="Everyday simulated payments, savings, missions and rewards on top of the Phase 1 historical "
                "reconstruction, evidence confidence, complementary score and consent-scoped partner reports. "
                "Synthetic data only; no real money; not a credit decision system.",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(DomainError)
async def domain_error_handler(_: Request, exc: DomainError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code,
                        content={"error": {"code": exc.code, "message": exc.message, "details": exc.details}})


API = "/api/v1"
app.include_router(routes_auth.router, prefix=API, tags=["auth"])
app.include_router(routes_ingest.router, prefix=API, tags=["ingestion"])
app.include_router(routes_records.router, prefix=API, tags=["records"])
app.include_router(routes_history.router, prefix=API, tags=["history"])
app.include_router(routes_passports.router, prefix=API, tags=["passports"])
app.include_router(routes_wallet.router, prefix=API, tags=["wallet"])
app.include_router(routes_savings.router, prefix=API, tags=["savings"])
app.include_router(routes_missions.router, prefix=API, tags=["missions"])
app.include_router(routes_learn.router, prefix=API, tags=["learn"])
app.include_router(routes_voice.router, prefix=API, tags=["voice"])
app.include_router(routes_access.router, prefix=API, tags=["access"])
app.include_router(routes_admin.router, prefix=API, tags=["admin"])
