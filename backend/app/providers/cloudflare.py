import json
import logging

import httpx

from app.core.config import Settings, get_settings
from app.providers.base import BaseAIProvider, ProviderError, extract_json_object

logger = logging.getLogger("hawasaathi.providers.cloudflare")

_FAST_FALLBACK_MODEL = "@cf/meta/llama-3.1-8b-instruct-fast"


class CloudflareProvider(BaseAIProvider):
    """Backup AI provider using Cloudflare Workers AI OpenAI-compatible REST endpoint."""

    name = "cloudflare"

    def __init__(self, settings: Settings | None = None) -> None:
        super().__init__()
        self.settings = settings or get_settings()

    def is_configured(self) -> bool:
        return self.settings.cloudflare_configured

    def unconfigured_reason(self) -> str | None:
        return self.settings.cloudflare_partial_config_reason

    def model_name(self) -> str:
        return self.settings.cloudflare_model.strip() or _FAST_FALLBACK_MODEL

    def _endpoint(self) -> str:
        account_id = self.settings.cloudflare_account_id.strip()
        return f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/v1/chat/completions"

    async def _post_model(self, target_model: str, headers: dict[str, str], base_payload: dict) -> str:
        req_payload = {**base_payload, "model": target_model}
        async with httpx.AsyncClient(timeout=self.settings.ai_timeout_seconds) as client:
            resp = await client.post(self._endpoint(), headers=headers, json=req_payload)
        if resp.status_code in (401, 403):
            raise ProviderError(
                f"Cloudflare authentication failed ({resp.status_code}).",
                retryable=False,
                status_code=resp.status_code,
            )
        if resp.status_code == 429 or resp.status_code >= 500:
            raise ProviderError(
                f"Cloudflare transient error ({resp.status_code}).",
                retryable=True,
                status_code=resp.status_code,
            )
        if 400 <= resp.status_code < 500:
            raise ProviderError(
                f"Cloudflare request rejected ({resp.status_code}).",
                retryable=False,
                status_code=resp.status_code,
            )
        resp.raise_for_status()
        body = resp.json()
        choices = body.get("choices") or []
        if not choices:
            raise ValueError("Missing choices in Cloudflare response.")
        return str(choices[0].get("message", {}).get("content") or "")

    async def generate_json(self, system_prompt: str, user_prompt: str) -> dict:
        headers = {
            "Authorization": f"Bearer {self.settings.cloudflare_api_token.strip()}",
            "Content-Type": "application/json",
        }
        base_payload = {
            "model": self.model_name(),
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.25,
            "max_tokens": 550,
        }

        async def _once() -> dict:
            configured_model = self.model_name()
            try:
                try:
                    content = await self._post_model(configured_model, headers, base_payload)
                except httpx.TimeoutException:
                    if configured_model == _FAST_FALLBACK_MODEL:
                        raise
                    logger.info("Configured Cloudflare model timed out; trying fast fallback model.")
                    content = await self._post_model(_FAST_FALLBACK_MODEL, headers, base_payload)

                if not content and configured_model != _FAST_FALLBACK_MODEL:
                    logger.info("Configured Cloudflare model returned empty content; trying fast fallback model.")
                    content = await self._post_model(_FAST_FALLBACK_MODEL, headers, base_payload)
                if not content:
                    raise ValueError("Empty content in Cloudflare response.")
                return extract_json_object(content, provider_label="Cloudflare")
            except httpx.TimeoutException as exc:
                raise ProviderError("Cloudflare request timed out.", retryable=True) from exc
            except httpx.HTTPError as exc:
                raise ProviderError(f"Cloudflare HTTP error: {type(exc).__name__}", retryable=True) from exc
            except (json.JSONDecodeError, ValueError, KeyError) as exc:
                raise ProviderError(f"Cloudflare returned malformed JSON: {exc}", retryable=False) from exc

        return await self.execute_with_breaker(_once, logger=logger, label="Cloudflare")
