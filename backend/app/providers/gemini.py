import asyncio
import json
import logging
from typing import Any

from google import genai
from google.genai import types
from google.genai.errors import APIError

from app.core.config import Settings, get_settings
from app.core.logging import redact_secrets
from app.providers.base import BaseAIProvider, ProviderError, retry_with_backoff

logger = logging.getLogger("hawasaathi.providers.gemini")


def _extract_json_object(raw_text: str) -> dict:
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        cleaned = "\n".join(lines).strip()
    parsed = json.loads(cleaned)
    if not isinstance(parsed, dict):
        raise ValueError("Gemini output JSON must be an object.")
    return parsed


class GeminiProvider(BaseAIProvider):
    """Primary AI provider using the official google-genai SDK."""

    name = "gemini"

    def __init__(self, settings: Settings | None = None, client: Any | None = None) -> None:
        super().__init__()
        self.settings = settings or get_settings()
        self._client = client

    def is_configured(self) -> bool:
        return self.settings.gemini_configured

    def model_name(self) -> str:
        return self.settings.gemini_model.strip() or "gemini-3.5-flash"

    def _get_client(self) -> Any:
        if self._client is None:
            self._client = genai.Client(api_key=self.settings.gemini_api_key.strip())
        return self._client

    def _call_sdk_sync(self, system_prompt: str, user_prompt: str) -> str:
        client = self._get_client()
        response = client.models.generate_content(
            model=self.model_name(),
            contents=user_prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                temperature=0.3,
                response_mime_type="application/json",
            ),
        )
        text = getattr(response, "text", None)
        if not text:
            raise ValueError("Empty text response from Gemini.")
        return str(text)

    async def generate_json(self, system_prompt: str, user_prompt: str) -> dict:
        if not self.is_configured():
            raise ProviderError("Gemini API key is not configured.", retryable=False)
        if not self.breaker.allow_request():
            raise ProviderError("Gemini circuit breaker is open.", retryable=False)

        async def _once() -> dict:
            try:
                raw_text = await asyncio.wait_for(
                    asyncio.to_thread(self._call_sdk_sync, system_prompt, user_prompt),
                    timeout=self.settings.ai_timeout_seconds,
                )
                return _extract_json_object(raw_text)
            except TimeoutError as exc:
                raise ProviderError("Gemini request timed out.", retryable=True) from exc
            except APIError as exc:
                code = getattr(exc, "code", None)
                retryable = code in (429, 500, 502, 503, 504)
                msg = redact_secrets(f"Gemini API error ({code}).")
                raise ProviderError(msg, retryable=retryable, status_code=code) from exc
            except (json.JSONDecodeError, ValueError) as exc:
                raise ProviderError(f"Gemini returned malformed JSON: {exc}", retryable=False) from exc
            except Exception as exc:
                msg = redact_secrets(f"Gemini unexpected error: {type(exc).__name__}")
                raise ProviderError(msg, retryable=True) from exc

        try:
            result = await retry_with_backoff(_once, max_attempts=2)
            self.breaker.record_success()
            return result
        except ProviderError as exc:
            open_now = exc.status_code in (401, 403)
            self.breaker.record_failure(str(exc), open_immediately=open_now)
            logger.warning("Gemini call failed: %s", redact_secrets(str(exc)))
            raise
