"""Extraction providers: deterministic mock (offline/tests) and Gemini (official
`google-genai` SDK, multimodal + JSON-schema structured output validated by Pydantic).

Extraction output is untrusted: it is persisted as a preview and only enters the
canonical history after deterministic validation and merchant confirmation."""

from __future__ import annotations

import hashlib
import json
import logging
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from pydantic import ValidationError

from app.core.config import Settings, get_settings
from app.core.errors import ProviderBadResponse, ProviderUnavailable
from app.services.extraction.schema import EXTRACTION_SYSTEM_PROMPT, ExtractionResult

log = logging.getLogger(__name__)
FIXTURE_DIR = Path(__file__).resolve().parents[3] / "fixtures" / "extractions"


@dataclass
class ExtractionOutcome:
    result: ExtractionResult
    provider: str  # "mock" | "gemini:<model>"
    is_mock: bool
    notes: list[str]


class DocumentExtractor(Protocol):
    name: str

    def extract(self, content: bytes, mime_type: str) -> ExtractionOutcome: ...


class MockExtractor:
    """Deterministic MOCK extractor: returns pre-recorded results for the synthetic fixture
    documents (matched by SHA-256). Any other file yields `unknown` with a warning, so
    nothing is fabricated. Results are clearly labeled as mock."""

    name = "mock"

    def __init__(self, fixture_dir: Path = FIXTURE_DIR):
        self.fixture_dir = fixture_dir

    def extract(self, content: bytes, mime_type: str) -> ExtractionOutcome:
        sha = hashlib.sha256(content).hexdigest()
        index_path = self.fixture_dir / "index.json"
        index = json.loads(index_path.read_text(encoding="utf-8")) if index_path.exists() else {}
        name = index.get(sha)
        if name:
            data = json.loads((self.fixture_dir / name).read_text(encoding="utf-8"))
            return ExtractionOutcome(ExtractionResult.model_validate(data), "mock", True,
                                     ["MOCK extraction: pre-recorded output for a synthetic fixture; no LLM call"])
        result = ExtractionResult(
            document_type="unknown",
            warnings=["MOCK extractor has no recorded output for this file; enter values manually "
                      "or configure EXTRACTION_PROVIDER=gemini"],
        )
        return ExtractionOutcome(result, "mock", True, ["MOCK extraction: no fixture match"])


_WIRE_SCHEMA_DROP = {"maxLength", "minLength", "maxItems", "minItems", "minimum", "maximum",
                     "exclusiveMinimum", "exclusiveMaximum", "pattern", "format", "title"}


def gemini_wire_schema() -> dict:
    """JSON schema sent to Gemini. Gemini's serving layer rejects schemas whose value
    constraints (maxLength, maxItems, minimum...) create too many decoding states
    (verified: HTTP 400 'too many states for serving'). The wire schema keeps the
    structure, types, enums and additionalProperties=false; the full constraints are
    still enforced afterwards by strict Pydantic validation of the response."""

    return wire_schema(ExtractionResult)


def wire_schema(model) -> dict:
    """Structure, types and enums of a Pydantic model without value constraints (see gemini_wire_schema)."""

    def strip(node):
        if isinstance(node, dict):
            return {k: strip(v) for k, v in node.items() if k not in _WIRE_SCHEMA_DROP}
        if isinstance(node, list):
            return [strip(v) for v in node]
        return node

    return strip(model.model_json_schema())


class GeminiExtractor:
    """Gemini multimodal extraction with JSON-schema structured output."""

    def __init__(self, settings: Settings):
        if not settings.gemini_api_key:
            raise ProviderUnavailable("GEMINI_API_KEY is not configured")
        from google import genai
        from google.genai import types

        self._types = types
        self.model = settings.gemini_model
        self.name = f"gemini:{self.model}"
        self.max_retries = settings.gemini_max_retries
        self.client = genai.Client(
            api_key=settings.gemini_api_key,
            http_options=types.HttpOptions(timeout=settings.gemini_timeout_seconds * 1000),
        )

    def extract(self, content: bytes, mime_type: str) -> ExtractionOutcome:
        types = self._types
        part = types.Part.from_bytes(data=content, mime_type=mime_type)
        config = types.GenerateContentConfig(
            system_instruction=EXTRACTION_SYSTEM_PROMPT,
            response_mime_type="application/json",
            response_json_schema=gemini_wire_schema(),
            temperature=0,
        )
        last_error: Exception | None = None
        for attempt in range(self.max_retries + 1):
            try:
                response = self.client.models.generate_content(
                    model=self.model,
                    contents=[part, "Extract the financial facts from this document into the JSON schema."],
                    config=config,
                )
                text = response.text
                if not text:
                    raise ProviderBadResponse("Gemini returned an empty response")
                result = ExtractionResult.model_validate_json(text)
                return ExtractionOutcome(result, self.name, False,
                                         ["Live Gemini extraction: untrusted until validated and reviewed"])
            except ValidationError as exc:
                last_error = ProviderBadResponse("Gemini output did not match the extraction schema",
                                                 details={"errors": exc.errors(include_url=False)[:5]})
            except ProviderBadResponse as exc:
                last_error = exc
            except Exception as exc:  # noqa: BLE001 - SDK raises varied network/API errors
                # Never log request content or credentials; API error messages are safe to show.
                code = getattr(exc, "code", None)
                log.warning("Gemini extraction attempt %s failed: %s %s", attempt + 1, type(exc).__name__, code)
                api_msg = str(getattr(exc, "message", "") or "")[:300]
                if isinstance(code, int) and 400 <= code < 500 and code != 429:
                    raise ProviderBadResponse(f"Gemini rejected the request ({code}): {api_msg}") from None
                last_error = ProviderUnavailable(f"Gemini request failed ({type(exc).__name__} {code or ''})".strip())
            if attempt < self.max_retries:
                time.sleep(min(2 ** attempt, 4))
        assert last_error is not None
        raise last_error


def get_extractor(settings: Settings | None = None) -> DocumentExtractor:
    s = settings or get_settings()
    if s.extraction_provider == "gemini":
        return GeminiExtractor(s)
    return MockExtractor()
