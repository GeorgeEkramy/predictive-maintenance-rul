"""Moving-window rate limiting, counted together when several instances run: through Redis, or through the
app's own database where there is no Redis."""

import logging
import math
import time

from limits import parse
from limits.storage import storage_from_string
from limits.strategies import MovingWindowRateLimiter
from sqlalchemy import delete, func, select
from sqlalchemy.orm import sessionmaker

from ..domain.ports import RateLimiter
from .db import RateLimitRow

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


class SqlRateLimiter:
    """One row per counted hit, kept until its window has passed."""

    def __init__(self, sessions: sessionmaker):
        self._sessions = sessions

    def check(self, key: str, rule: str) -> int:
        item, now, key = parse(rule), time.time(), key[:200]
        with self._sessions.begin() as session:
            if session.get_bind().dialect.name == "postgresql":  # one instance at a time counts a key
                session.execute(select(func.pg_advisory_xact_lock(func.hashtext(key))))
            session.execute(delete(RateLimitRow).where(RateLimitRow.until <= now))
            hits, first = session.execute(
                select(func.count(), func.min(RateLimitRow.until)).where(RateLimitRow.key == key)
            ).one()
            if hits >= item.amount:
                return max(1, math.ceil(first - now))
            session.add(RateLimitRow(key=key, until=now + item.get_expiry()))
        return 0


class FallbackRateLimiter:
    """If the shared store is unreachable, keep limiting per process rather than not at all."""

    def __init__(self, primary: RateLimiter, fallback: RateLimiter):
        self._primary, self._fallback = primary, fallback

    def check(self, key: str, rule: str) -> int:
        try:
            return self._primary.check(key, rule)
        except Exception:
            logger.exception("rate limit storage unavailable, using in-process limits")
            return self._fallback.check(key, rule)


def build_rate_limiter(storage_uri: str, sessions: sessionmaker) -> RateLimiter:
    """``memory://`` counts per process, ``database`` in the app's database, ``redis://...`` in Redis."""
    if storage_uri.startswith("memory"):
        return WindowRateLimiter(storage_uri)
    primary = SqlRateLimiter(sessions) if storage_uri == "database" else WindowRateLimiter(storage_uri)
    return FallbackRateLimiter(primary, WindowRateLimiter("memory://"))
