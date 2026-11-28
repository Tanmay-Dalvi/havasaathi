import asyncio
import json
import logging
import secrets
import time
from abc import ABC, abstractmethod
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Literal, TypeVar

from app.core.logging import redact_secrets

T = TypeVar("T")
CircuitState = Literal["closed", "open", "half_open"]


def extract_json_object(raw_text: str, provider_label: str = "AI provider") -> dict:
    """Strip optional Markdown fences and parse a JSON object payload."""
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
        raise ValueError(f"{provider_label} output JSON must be an object.")
    return parsed


class ProviderError(Exception):
    """Normalized AI provider error distinguishing retryable vs permanent failures."""

    def __init__(self, message: str, retryable: bool = False, status_code: int | None = None) -> None:
        super().__init__(message)
        self.retryable = retryable
        self.status_code = status_code


@dataclass
class CircuitBreaker:
    failure_threshold: int = 3
    recovery_timeout_seconds: float = 60.0
    failure_count: int = 0
    state: CircuitState = "closed"
    opened_at: float | None = None
    last_error: str | None = None

    def allow_request(self) -> bool:
        if self.state == "closed":
            return True
        if self.state == "open":
            if self.opened_at is not None and (time.monotonic() - self.opened_at) >= self.recovery_timeout_seconds:
                self.state = "half_open"
                return True
            return False
        # half_open permits single probe
        return True

    def record_success(self) -> None:
        self.failure_count = 0
        self.state = "closed"
        self.opened_at = None
        self.last_error = None

    def record_failure(self, error_summary: str, open_immediately: bool = False) -> None:
        self.last_error = error_summary[:180]
        if open_immediately:
            self.failure_count = self.failure_threshold
            self.state = "open"
            self.opened_at = time.monotonic()
            return

        self.failure_count += 1
        if self.failure_count >= self.failure_threshold or self.state == "half_open":
            self.state = "open"
            self.opened_at = time.monotonic()

    def reset(self) -> None:
        self.failure_count = 0
        self.state = "closed"
        self.opened_at = None
        self.last_error = None


async def retry_with_backoff(coro_factory, max_attempts: int = 2, base_delay: float = 0.25):
    """Bounded exponential backoff with jitter for transient errors only."""
    last_exc: Exception | None = None
    for attempt in range(1, max_attempts + 1):
        try:
            return await coro_factory()
        except ProviderError as exc:
            last_exc = exc
            if not exc.retryable or attempt >= max_attempts:
                raise
            delay = base_delay * (2 ** (attempt - 1)) + secrets.SystemRandom().uniform(0.0, 0.15)
            await asyncio.sleep(delay)
    if last_exc:
        raise last_exc
    raise ProviderError("Unknown provider failure", retryable=False)


class BaseAIProvider(ABC):
    name: Literal["gemini", "cloudflare"]

    def __init__(self) -> None:
        self.breaker = CircuitBreaker()

    @abstractmethod
    def is_configured(self) -> bool: ...

    @abstractmethod
    def model_name(self) -> str: ...

    @abstractmethod
    async def generate_json(self, system_prompt: str, user_prompt: str) -> dict: ...

    def unconfigured_reason(self) -> str | None:
        return None

    async def execute_with_breaker(
        self,
        attempt_fn: Callable[[], Awaitable[T]],
        logger: logging.Logger,
        label: str,
        max_attempts: int = 2,
    ) -> T:
        """Execute a provider request guarded by configuration check, circuit breaker, and retry policy."""
        if not self.is_configured():
            raise ProviderError(f"{label} credentials are not configured.", retryable=False)
        if not self.breaker.allow_request():
            raise ProviderError(f"{label} circuit breaker is open.", retryable=False)

        try:
            result = await retry_with_backoff(attempt_fn, max_attempts=max_attempts)
            self.breaker.record_success()
            return result
        except ProviderError as exc:
            open_now = exc.status_code in (400, 401, 403)
            self.breaker.record_failure(str(exc), open_immediately=open_now)
            logger.warning("%s call failed: %s", label, redact_secrets(str(exc)))
            raise

    def status_snapshot(self) -> dict:
        configured = self.is_configured()
        last_error: str | None = self.breaker.last_error
        if not configured:
            status = "unconfigured"
            last_error = last_error or self.unconfigured_reason()
        elif self.breaker.state == "open":
            status = "open_circuit"
        elif self.breaker.failure_count > 0:
            status = "degraded"
        else:
            status = "ready"
        return {
            "name": self.name,
            "configured": configured,
            "circuit_state": self.breaker.state,
            "status": status,
            "model": self.model_name() if configured else None,
            "last_error": last_error,
        }
