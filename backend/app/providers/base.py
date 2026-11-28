import asyncio
import secrets
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Literal

CircuitState = Literal["closed", "open", "half_open"]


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

    def status_snapshot(self) -> dict:
        configured = self.is_configured()
        if not configured:
            status = "unconfigured"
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
            "last_error": self.breaker.last_error,
        }
