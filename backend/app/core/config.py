"""Application settings. All values come from environment variables or `.env`.

No credentials are hard-coded. In demo mode a random JWT secret is generated at
startup when none is configured (tokens then expire on restart)."""

from __future__ import annotations

import secrets
from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(BACKEND_DIR.parent / ".env", BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Inclusion (working name, formerly BASMA)"
    # SQLite is the tested local/demo fallback; PostgreSQL URL works via docker-compose.
    database_url: str = f"sqlite:///{(BACKEND_DIR / 'inclusion_demo.db').as_posix()}"
    # Synthetic demo mode enables POST /demo/payments and mock partners.
    demo_mode: bool = True

    jwt_secret: str = Field(default_factory=lambda: secrets.token_urlsafe(48))
    jwt_algorithm: str = "HS256"
    jwt_ttl_minutes: int = 12 * 60

    # Private document storage (never served publicly).
    storage_dir: Path = BACKEND_DIR / "storage"
    max_upload_bytes: int = 10 * 1024 * 1024
    max_pdf_pages: int = 10

    # Extraction provider: "mock" (deterministic, no network) or "gemini".
    extraction_provider: str = "mock"
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-2.5-flash"
    gemini_timeout_seconds: int = 60
    gemini_max_retries: int = 2
    # Phase 2 mission recommendations: "deterministic" (default, no network) or "gemini"
    # (validated server-side; deterministic fallback when the key is missing or output is invalid).
    recommendation_provider: str = "deterministic"
    # Phase 3 voice accounting (uses EXTRACTION_PROVIDER=gemini and the Gemini key; D42/D44).
    voice_model: str | None = None  # defaults to GEMINI_MODEL
    voice_source_confidence: int = 30  # self-reported base; clamped to <= 30 by the evidence policy
    voice_max_seconds: int = 60
    voice_max_bytes: int = 10 * 1024 * 1024
    voice_unknown_duration_max_bytes: int = 2 * 1024 * 1024  # bound when the container has no duration header
    voice_rate_limit_per_hour: int = 20

    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
