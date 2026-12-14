"""In-memory sliding-window rate limiter using SHA-256 hashed client identifiers.

Raw IP addresses are hashed immediately and never stored or logged.
"""

import hashlib
import time
from collections import defaultdict, deque
from collections.abc import Callable

from fastapi import HTTPException, Request, status

from services.auth import decode_access_token


class RateLimiter:
    def __init__(self) -> None:
        self._requests: dict[str, deque[float]] = defaultdict(deque)

    def is_allowed(
        self, client_key: str, max_requests: int, window_seconds: int
    ) -> tuple[bool, int]:
        now = time.monotonic()
        cutoff = now - window_seconds
        bucket = self._requests[client_key]

        while bucket and bucket[0] <= cutoff:
            bucket.popleft()

        if len(bucket) < max_requests:
            bucket.append(now)
            return True, 0

        retry_after = int(bucket[0] - cutoff) + 1
        return False, retry_after

    def clear(self, client_key: str) -> None:
        self._requests.pop(client_key, None)

    def clear_all(self) -> None:
        self._requests.clear()


_rate_limiter = RateLimiter()


def get_client_identifier(request: Request, key_prefix: str) -> str:
    forwarded_for = request.headers.get("X-Forwarded-For")
    if forwarded_for:
        raw_ip = forwarded_for.split(",")[0].strip()
    else:
        raw_ip = request.client.host if request.client else "unknown"
    ip_hash = hashlib.sha256(raw_ip.encode()).hexdigest()
    return f"{key_prefix}:{ip_hash}"


def make_rate_limit_dependency(
    max_requests: int,
    window_seconds: int,
    key_prefix: str,
    *,
    by_account: bool = False,
) -> Callable:
    async def _dependency(request: Request) -> None:
        auth_header = request.headers.get("Authorization", "")
        account_id = (
            decode_access_token(auth_header[7:])
            if by_account and auth_header.startswith("Bearer ")
            else None
        )
        if account_id:
            account_hash = hashlib.sha256(account_id.encode()).hexdigest()
            client_key = f"{key_prefix}:account:{account_hash}"
        else:
            client_key = get_client_identifier(request, key_prefix)

        allowed, retry_after = _rate_limiter.is_allowed(
            client_key=client_key,
            max_requests=max_requests,
            window_seconds=window_seconds,
        )
        if not allowed:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Rate limit exceeded. Please slow down.",
                headers={"Retry-After": str(retry_after)},
            )

    return _dependency
