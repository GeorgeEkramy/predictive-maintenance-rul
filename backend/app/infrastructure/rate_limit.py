"""Moving-window rate limiting, shared through Redis when several replicas run."""

import logging
import math
import time

from limits import parse
from limits.storage import storage_from_string
from limits.strategies import MovingWindowRateLimiter

logger = logging.getLogger(__name__)


class WindowRateLimiter:
    def __init__(self, storage_uri: str):
        self._limiter = MovingWindowRateLimiter(storage_from_string(storage_uri))

    def check(self, key: str, rule: str) -> int:
        item = parse(rule)
        if self._limiter.hit(item, key):
            return 0
        reset = self._limiter.get_window_stats(item, key).reset_time
        return max(1, math.ceil(reset - time.time()))


class FallbackRateLimiter:
    """If Redis is unreachable, keep limiting per process rather than not at all."""

    def __init__(self, primary: WindowRateLimiter, fallback: WindowRateLimiter):
        self._primary, self._fallback = primary, fallback

    def check(self, key: str, rule: str) -> int:
        try:
            return self._primary.check(key, rule)
        except Exception:
            logger.exception("rate limit storage unavailable, using in-process limits")
            return self._fallback.check(key, rule)


def build_rate_limiter(storage_uri: str) -> WindowRateLimiter | FallbackRateLimiter:
    primary = WindowRateLimiter(storage_uri)
    if storage_uri.startswith("memory"):
        return primary
    return FallbackRateLimiter(primary, WindowRateLimiter("memory://"))
