import time
from collections import defaultdict, deque
from collections.abc import Callable

from fastapi import HTTPException, Request, Response, status
from starlette.middleware.base import BaseHTTPMiddleware


class SlidingWindowRateLimiter:
    """In-memory per-IP sliding-window rate limiter for expensive endpoints."""

    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str, max_requests: int, window_seconds: int) -> None:
        now = time.monotonic()
        bucket = self._hits[key]
        cutoff = now - window_seconds
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= max_requests:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Rate limit exceeded. Please wait briefly before retrying.",
                headers={"Retry-After": str(window_seconds)},
            )
        bucket.append(now)

    def reset(self) -> None:
        self._hits.clear()


rate_limiter = SlidingWindowRateLimiter()


def make_rate_limit_dependency(
    scope: str, max_requests: int, window_seconds: int = 60
) -> Callable[[Request], None]:
    def _limit(request: Request) -> None:
        client_ip = request.client.host if request.client else "unknown"
        rate_limiter.check(f"{scope}:{client_ip}", max_requests=max_requests, window_seconds=window_seconds)

    return _limit


class SecurityAndSizeLimitMiddleware(BaseHTTPMiddleware):
    """Enforces request body size caps and attaches defensive HTTP security headers."""

    def __init__(self, app, max_body_bytes: int = 65536) -> None:
        super().__init__(app)
        self.max_body_bytes = max_body_bytes

    async def dispatch(self, request: Request, call_next) -> Response:
        content_length = request.headers.get("content-length")
        if content_length is not None:
            try:
                if int(content_length) > self.max_body_bytes:
                    return Response(
                        content='{"detail":"Request payload exceeds maximum allowed size."}',
                        status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                        media_type="application/json",
                    )
            except ValueError:
                return Response(
                    content='{"detail":"Invalid Content-Length header."}',
                    status_code=status.HTTP_400_BAD_REQUEST,
                    media_type="application/json",
                )

        body = await request.body()
        if len(body) > self.max_body_bytes:
            return Response(
                content='{"detail":"Request payload exceeds maximum allowed size."}',
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                media_type="application/json",
            )

        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "geolocation=(self)"
        response.headers["Cache-Control"] = "no-store"
        return response
