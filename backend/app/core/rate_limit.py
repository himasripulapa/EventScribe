"""In-memory sliding-window rate limiter aware of X-Forwarded-For proxy headers."""

from collections import defaultdict, deque
import threading
import time
from typing import Callable, Deque, Dict, Tuple

from fastapi import HTTPException, Request, status

from app.core.config import get_settings


def get_client_ip(request: Request) -> str:
    """Extract client IP from X-Forwarded-For (Render/reverse proxy) or socket peer."""
    forwarded_for = request.headers.get("x-forwarded-for")
    if forwarded_for:
        for candidate in forwarded_for.split(","):
            ip = candidate.strip()
            if ip:
                return ip
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


class SlidingWindowRateLimiter:
    """Thread-safe sliding-window rate limiter keyed by (scope, client_ip)."""

    def __init__(self) -> None:
        self._buckets: Dict[Tuple[str, str], Deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, scope: str, client_ip: str, max_requests: int, window_seconds: int) -> int:
        """
        Record a request if under limit.

        Returns 0 if allowed, or retry_after_seconds (>0) if limit exceeded.
        """
        now = time.monotonic()
        cutoff = now - window_seconds
        key = (scope, client_ip)

        with self._lock:
            bucket = self._buckets[key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()

            if len(bucket) >= max_requests:
                oldest = bucket[0]
                retry_after = max(1, int(window_seconds - (now - oldest)) + 1)
                return retry_after

            bucket.append(now)
            return 0

    def reset(self) -> None:
        """Clear all tracked rate-limit buckets (used in tests)."""
        with self._lock:
            self._buckets.clear()


rate_limiter = SlidingWindowRateLimiter()


def reset_rate_limits() -> None:
    """Reset the global rate limiter state."""
    rate_limiter.reset()


def build_rate_limit_dependency(
    scope: str,
    max_requests_attr: str,
    window_seconds_attr: str,
) -> Callable[[Request], None]:
    """Create a FastAPI dependency enforcing configured rate limits per client IP."""

    def dependency(request: Request) -> None:
        settings = get_settings()
        if not settings.RATE_LIMIT_ENABLED:
            return

        max_requests = int(getattr(settings, max_requests_attr))
        window_seconds = int(getattr(settings, window_seconds_attr))
        client_ip = get_client_ip(request)
        retry_after = rate_limiter.check(scope, client_ip, max_requests, window_seconds)
        if retry_after > 0:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Rate limit exceeded for {scope}. Please retry in {retry_after} seconds.",
                headers={"Retry-After": str(retry_after)},
            )

    return dependency
