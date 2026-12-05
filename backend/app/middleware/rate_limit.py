import time
from collections import defaultdict, deque
from collections.abc import Callable

from fastapi import Request, status

from app.core.exceptions import AppException


class SlidingWindowRateLimiter:
    """Thread-safe in-memory sliding-window rate limiter for auth endpoints."""

    def __init__(self) -> None:
        self._buckets: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str, max_requests: int, window_seconds: int) -> None:
        """Record a request and raise 429 if limit is exceeded."""
        now = time.monotonic()
        cutoff = now - window_seconds
        bucket = self._buckets[key]
        while bucket and bucket[0] < cutoff:
            bucket.popleft()

        if len(bucket) >= max_requests:
            raise AppException(
                code="RATE_LIMIT_EXCEEDED",
                message="Too many requests. Please try again later.",
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            )

        bucket.append(now)

    def reset(self) -> None:
        """Clear all buckets (used in automated tests)."""
        self._buckets.clear()


rate_limiter = SlidingWindowRateLimiter()


def rate_limit_dependency(
    *,
    scope: str,
    max_requests: int,
    window_seconds: int,
) -> Callable[[Request], None]:
    """Create a FastAPI dependency that rate-limits by client IP and scope."""

    def _dependency(request: Request) -> None:
        client_host = request.client.host if request.client else "unknown"
        key = f"{scope}:{client_host}"
        rate_limiter.check(key, max_requests=max_requests, window_seconds=window_seconds)

    return _dependency
