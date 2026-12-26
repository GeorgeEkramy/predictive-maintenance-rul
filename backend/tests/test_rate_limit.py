"""Counts have to be shared: an attacker must not get a fresh allowance from each instance."""

import time

from fastapi.testclient import TestClient

from app.infrastructure.db import build_sessions, create_schema
from app.infrastructure.rate_limit import SqlRateLimiter
from app.main import create_app


def test_every_instance_counts_sign_in_attempts_together(settings):
    shared = settings.model_copy(update={"rate_limit_storage": "database", "limit_login": "3/minute"})
    wrong = {"username": "nobody", "password": "not-the-password"}
    with TestClient(create_app(shared)) as one, TestClient(create_app(shared)) as other:
        codes = [app.post("/api/v1/auth/login", json=wrong).status_code for app in (one, other, one, other)]
    assert codes == [401, 401, 401, 429]


def test_a_counted_attempt_expires_after_its_window(settings, monkeypatch):
    sessions = build_sessions(settings.database_url)
    create_schema(sessions)
    limiter, now = SqlRateLimiter(sessions), [1000.0]
    monkeypatch.setattr(time, "time", lambda: now[0])
    assert [limiter.check("login:somewhere", "2/minute") for _ in range(3)] == [0, 0, 60]
    now[0] += 61
    assert limiter.check("login:somewhere", "2/minute") == 0
