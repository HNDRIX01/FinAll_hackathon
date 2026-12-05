"""FastAPI application entry point: `uvicorn app.main:app --reload` from backend/."""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import routes_auth, routes_ingest, routes_passports, routes_records
from app.core.config import get_settings
from app.core.errors import DomainError

settings = get_settings()
app = FastAPI(
    title="Inclusion API (working name; formerly BASMA) — Phase 1 synthetic demo",
    version="0.1.0",
    description="Historical financial reconstruction, evidence confidence, complementary score and "
                "permissioned financial passport. Synthetic data only; not a credit decision system.",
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
app.include_router(routes_passports.router, prefix=API, tags=["passports"])
