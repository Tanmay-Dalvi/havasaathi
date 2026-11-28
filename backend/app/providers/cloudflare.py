import json
import logging

import httpx

from app.core.config import Settings, get_settings
from app.core.logging import redact_secrets
from app.providers.base import BaseAIProvider, ProviderError, retry_with_backoff
from app.providers.gemini import _extract_json_object

logger = logging.getLogger("hawasaathi.providers.cloudflare")


class CloudflareProvider(BaseAIProvider):
    """Backup AI provider using Cloudflare Workers AI OpenAI-compatible REST endpoint."""

    name = "cloudflare"

    def __init__(self, settings: Settings | None = None) -> None:
        super().__init__()
        self.settings = settings or get_settings()

    def is_configured(self) -> bool:
        return self.settings.cloudflare_configured

    def model_name(self) -> str:
        return self.settings.cloudflare_model.strip() or "@cf/meta/llama-3.1-8b-instruct-fast"

    def _endpoint(self) -> str:
        account_id = self.settings.cloudflare_account_id.strip()
        return f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/v1/chat/completions"

    async def generate_json(self, system_prompt: str, user_prompt: str) -> dict:
        if not self.is_configured():
            raise ProviderError("Cloudflare Workers AI credentials are not configured.", retryable=False)
        if not self.breaker.allow_request():
            raise ProviderError("Cloudflare circuit breaker is open.", retryable=False)

        headers = {
            "Authorization": f"Bearer {self.settings.cloudflare_api_token.strip()}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.model_name(),
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.25,
            "max_tokens": 550,
        }

        async def _post_model(target_model: str) -> dict:
            req_payload = {**payload, "model": target_model}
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
            resp.raise_for_status()
            body = resp.json()
            choices = body.get("choices") or []
            if not choices:
                raise ValueError("Missing choices in Cloudflare response.")
            content = choices[0].get("message", {}).get("content") or ""
            return {"content": content}

        async def _once() -> dict:
            try:
                try:
                    res = await _post_model(self.model_name())
                    content = res["content"]
                except httpx.TimeoutException:
                    if self.model_name() != "@cf/meta/llama-3.1-8b-instruct-fast":
                        logger.info("Configured Cloudflare model timed out; trying fast fallback model.")
                        res = await _post_model("@cf/meta/llama-3.1-8b-instruct-fast")
                        content = res["content"]
                    else:
                        raise

                if not content and self.model_name() != "@cf/meta/llama-3.1-8b-instruct-fast":
                    logger.info("Configured Cloudflare model returned empty content; trying fast fallback model.")
                    res = await _post_model("@cf/meta/llama-3.1-8b-instruct-fast")
                    content = res["content"]
                if not content:
                    raise ValueError("Empty content in Cloudflare response.")
                return _extract_json_object(content)
            except httpx.TimeoutException as exc:
                raise ProviderError("Cloudflare request timed out.", retryable=True) from exc
            except httpx.HTTPError as exc:
                raise ProviderError(f"Cloudflare HTTP error: {type(exc).__name__}", retryable=True) from exc
            except (json.JSONDecodeError, ValueError, KeyError) as exc:
                raise ProviderError(f"Cloudflare returned malformed JSON: {exc}", retryable=False) from exc

        try:
            result = await retry_with_backoff(_once, max_attempts=2)
            self.breaker.record_success()
            return result
        except ProviderError as exc:
            open_now = exc.status_code in (401, 403)
            self.breaker.record_failure(str(exc), open_immediately=open_now)
            logger.warning("Cloudflare call failed: %s", redact_secrets(str(exc)))
            raise
