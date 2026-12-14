"""Privacy-safe sliding-window rate limiting."""

from .rate_limit import (
    RateLimiter,
    _rate_limiter,
    get_client_identifier,
    make_rate_limit_dependency,
)

__all__ = [
    "RateLimiter",
    "_rate_limiter",
    "get_client_identifier",
    "make_rate_limit_dependency",
]
