import asyncio
import json
import logging
from typing import Any

from google import genai
from google.genai import types
from google.genai.errors import APIError

from app.core.config import Settings, get_settings
from app.core.logging import redact_secrets
from app.providers.base import BaseAIProvider, ProviderError, extract_json_object

logger = logging.getLogger("hawasaathi.providers.gemini")


class GeminiProvider(BaseAIProvider):
    """Primary AI provider using the official google-genai SDK."""

    name = "gemini"

    def __init__(self, settings: Settings | None = None, client: Any | None = None) -> None:
        super().__init__()
        self.settings = settings or get_settings()
        self._client = client

    def is_configured(self) -> bool:
        return self.settings.gemini_configured

    def unconfigured_reason(self) -> str | None:
        if self.settings.gemini_api_key.strip() and not self.is_configured():
            return "Placeholder GEMINI_API_KEY ignored; configure a valid Google AI Studio key."
        return None

    def model_name(self) -> str:
        return self.settings.gemini_model.strip() or "gemini-3.5-flash"

    def _get_client(self) -> Any:
        if self._client is None:
            timeout_ms = int(self.settings.ai_timeout_seconds * 1000)
            # Disable SDK-internal tenacity retries so our bounded retry_with_backoff
            # controls total latency and failover to Cloudflare cleanly.
            self._client = genai.Client(
                api_key=self.settings.gemini_api_key.strip(),
                http_options=types.HttpOptions(
                    timeout=timeout_ms,
                    retry_options=types.HttpRetryOptions(attempts=1),
                ),
            )
        return self._client

    def _call_sdk_sync(self, system_prompt: str, user_prompt: str) -> str:
        client = self._get_client()
        model = self.model_name()
        lowered = model.lower()
        thinking_cfg = (
            types.ThinkingConfig(thinking_budget=0)
            if ("flash" in lowered and "lite" not in lowered and "image" not in lowered)
            else None
        )
        response = client.models.generate_content(
            model=model,
            contents=user_prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                temperature=0.3,
                response_mime_type="application/json",
                max_output_tokens=1000,
                thinking_config=thinking_cfg,
            ),
        )
        text = getattr(response, "text", None)
        if not text:
            raise ValueError("Empty text response from Gemini.")
        return str(text)

    async def generate_json(self, system_prompt: str, user_prompt: str) -> dict:
        async def _once() -> dict:
            try:
                raw_text = await asyncio.wait_for(
                    asyncio.to_thread(self._call_sdk_sync, system_prompt, user_prompt),
                    timeout=self.settings.ai_timeout_seconds + 2.0,
                )
                return extract_json_object(raw_text, provider_label="Gemini")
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

        return await self.execute_with_breaker(_once, logger=logger, label="Gemini")
