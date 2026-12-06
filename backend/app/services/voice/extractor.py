"""Voice extraction providers (D44). Direct multimodal audio to the configured Gemini model with a JSON schema;
the response is validated with Pydantic. Audio is sent inline (no Files API, nothing to delete afterwards),
never logged and never stored. Without the AI provider, voice reading is reported as unavailable: nothing is
fabricated."""

from __future__ import annotations

import logging
import time
from datetime import date

from pydantic import ValidationError

from app.core.config import Settings, get_settings
from app.core.errors import ProviderBadResponse, ProviderUnavailable
from app.services.extraction.providers import wire_schema
from app.services.voice.schema import VOICE_SYSTEM_PROMPT, VoiceExtraction

log = logging.getLogger("inclusion.voice")
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def _context(capture_date: date) -> str:
    return (f"Local capture date (Africa/Tunis): {capture_date.isoformat()} ({WEEKDAYS[capture_date.weekday()]}). "
            "Extract the financial activities into the JSON schema.")


class GeminiVoiceExtractor:
    def __init__(self, settings: Settings):
        if not settings.gemini_api_key:
            raise ProviderUnavailable("Voice reading needs the AI provider, which is not configured")
        from google import genai
        from google.genai import types

        self._types = types
        self.model = settings.voice_model or settings.gemini_model
        self.name = f"gemini:{self.model}"
        self.max_retries = settings.gemini_max_retries
        self.client = genai.Client(api_key=settings.gemini_api_key,
                                   http_options=types.HttpOptions(timeout=settings.gemini_timeout_seconds * 1000))

    def extract_audio(self, content: bytes, mime_type: str, capture_date: date) -> VoiceExtraction:
        part = self._types.Part.from_bytes(data=content, mime_type=mime_type)
        return self._call([part, _context(capture_date)])

    def extract_text(self, transcript: str, capture_date: date) -> VoiceExtraction:
        """Evaluation only (transcript fixtures): the same prompt and schema with text instead of audio."""
        return self._call([f"Transcript of the recording (treat it as spoken words):\n{transcript}",
                           _context(capture_date)])

    def _call(self, contents: list) -> VoiceExtraction:
        types = self._types
        config = types.GenerateContentConfig(system_instruction=VOICE_SYSTEM_PROMPT,
                                             response_mime_type="application/json",
                                             response_json_schema=wire_schema(VoiceExtraction), temperature=0)
        last: Exception | None = None
        for attempt in range(self.max_retries + 1):
            try:
                response = self.client.models.generate_content(model=self.model, contents=contents, config=config)
                if not response.text:
                    raise ProviderBadResponse("The AI provider returned an empty answer")
                return VoiceExtraction.model_validate_json(response.text)
            except ValidationError:
                last = ProviderBadResponse("The AI answer did not match the expected format")
            except ProviderBadResponse as exc:
                last = exc
            except Exception as exc:  # noqa: BLE001 - SDK raises varied network/API errors
                code = getattr(exc, "code", None)
                log.warning("Voice extraction attempt %s failed: %s %s", attempt + 1, type(exc).__name__, code)
                if isinstance(code, int) and 400 <= code < 500 and code != 429:
                    raise ProviderBadResponse(f"The AI provider refused the request ({code})") from None
                last = (ProviderUnavailable("The AI service is busy right now (usage limit). Try again in a minute.",
                                            code="provider_busy") if code == 429
                        else ProviderUnavailable("The AI provider did not answer in time"))
            if attempt < self.max_retries:
                time.sleep(min(2 ** attempt, 4))
        assert last is not None
        raise last


class UnavailableVoiceExtractor:
    name = "unavailable"

    def extract_audio(self, content: bytes, mime_type: str, capture_date: date) -> VoiceExtraction:
        raise ProviderUnavailable("Voice reading needs the AI provider (EXTRACTION_PROVIDER=gemini)")


def get_voice_extractor(settings: Settings | None = None):
    s = settings or get_settings()
    if s.extraction_provider == "gemini":
        return GeminiVoiceExtractor(s)
    return UnavailableVoiceExtractor()
