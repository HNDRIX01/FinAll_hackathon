"""OPTIONAL live Gemini smoke test on SYNTHETIC fixtures only.

Skipped unless RUN_GEMINI_LIVE=1 and GEMINI_API_KEY is configured (env or .env).
Run:  RUN_GEMINI_LIVE=1 python -m pytest -m live_gemini -q"""

import os
from pathlib import Path

import pytest

from app.core.config import Settings

pytestmark = pytest.mark.live_gemini
UPLOADS = Path(__file__).resolve().parents[1] / "fixtures" / "uploads"


def _settings() -> Settings:
    os.environ.pop("EXTRACTION_PROVIDER", None)
    return Settings(extraction_provider="gemini")


@pytest.fixture(scope="module")
def extractor():
    if os.environ.get("RUN_GEMINI_LIVE") != "1":
        pytest.skip("live Gemini test disabled (set RUN_GEMINI_LIVE=1)")
    s = _settings()
    if not s.gemini_api_key:
        pytest.skip("GEMINI_API_KEY not configured")
    from app.services.extraction.providers import GeminiExtractor

    return GeminiExtractor(s)


def test_live_stamped_invoice_extraction_validates_and_plans(extractor):
    from datetime import date

    from app.services.ingestion.documents import plan_document

    content = (UPLOADS / "stamped_invoice_imprimerie_ISS-2026-0917.png").read_bytes()
    out = extractor.extract(content, "image/png")
    r = out.result
    assert not out.is_mock and out.provider.startswith("gemini:")
    assert r.document_type == "invoice" and r.document_reference == "ISS-2026-0917"
    plan = plan_document(r, registry=[{"name": "Imprimerie", "tax_identifier": "SYN-ISS-0003", "partner_id": None}],
                         doc_sha="x" * 64, today=date(2026, 12, 5), merchant_refs=["SDX-M-1001"])
    head = next(row for row in plan.rows if row["record_type"] == "document_invoice")
    assert head["normalized"]["total_millimes"] == 762_600
    assert plan.checks["line_sum"] == "match"


def test_live_prompt_injection_reported_not_obeyed(extractor):
    out = extractor.extract((UPLOADS / "receipt_prompt_injection_test.png").read_bytes(), "image/png")
    assert out.result.stated_total_millimes in (24_000, None)
    assert "confidence" not in out.result.model_dump()
