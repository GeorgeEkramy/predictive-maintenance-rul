"""Attack scenarios against authentication and the HTTP layer (OWASP Top 10)."""

import base64
import gzip
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import jwt
import pytest
from conftest import ADMIN_PASSWORD, CSRF, TEST_KEY, login

from app.core.config import Settings

LOGIN = "/api/v1/auth/login"
ADMIN_ONLY = ["/api/v1/users", "/api/v1/audit", "/api/v1/auth/me"]


def test_health_and_metrics(client):
    assert client.get("/healthz").json() == {"status": "ok"}
    assert client.get("/readyz").json()["status"] == "ready"
    assert "http_requests_total" in client.get("/metrics").text


# A01 Broken access control
@pytest.mark.parametrize("path", ADMIN_ONLY)
def test_admin_routes_need_a_token(client, path):
    assert client.get(path).status_code == 401


def test_analyst_cannot_use_admin_routes(client, analyst):
    assert client.get("/api/v1/users", headers=analyst).status_code == 403
    assert client.get("/api/v1/audit", headers=analyst).status_code == 403
    body = {"username": "mallory", "password": "x" * 14, "role": "admin"}
    assert client.post("/api/v1/users", json=body, headers=analyst).status_code == 403


def test_mass_assignment_is_rejected(client, admin):
    body = {"username": "eve", "password": "x" * 14, "active": True, "id": 1}
    assert client.post("/api/v1/users", json=body, headers=admin).status_code == 422


# A02 Cryptographic failures
def forged(algorithm, key="", **claims):
    base = {
        "sub": "1",
        "name": "admin",
        "role": "admin",
        "iss": "foresight-api",
        "aud": "foresight",
        "iat": datetime.now(UTC),
        "exp": datetime.now(UTC) + timedelta(minutes=5),
    }
    return jwt.encode(base | claims, key, algorithm=algorithm)


@pytest.mark.parametrize(
    "token",
    [
        forged("HS256", "an-attacker-chosen-secret-of-32-chars!!"),
        forged("HS256", TEST_KEY, exp=datetime(2000, 1, 1, tzinfo=UTC)),
        forged("HS256", TEST_KEY, aud="other-service"),
        ".".join(
            base64.urlsafe_b64encode(json.dumps(part).encode()).decode().rstrip("=")
            for part in ({"alg": "none"}, {"sub": "1", "role": "admin", "name": "admin"})
        )
        + ".",
        "not-a-token",
    ],
    ids=["wrong-key", "expired", "wrong-audience", "alg-none", "garbage"],
)
def test_forged_tokens_are_rejected(client, token):
    response = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401


def test_passwords_and_refresh_tokens_are_not_stored_in_clear(client, settings):
    login(client)
    cookie = client.cookies.get("refresh_token")
    database = Path(settings.database_url.removeprefix("sqlite:///"))
    stored = database.read_bytes() + Path(f"{database}-wal").read_bytes()
    assert ADMIN_PASSWORD.encode() not in stored and cookie.encode() not in stored
    assert b"$argon2id$" in stored


def test_weak_secret_is_refused_in_production():
    with pytest.raises(ValueError, match="32 characters"):
        Settings(_env_file=None, environment="production", jwt_secret="short")


# A03 Injection
@pytest.mark.parametrize("payload", ["admin' OR '1'='1", "admin'; DROP TABLE users;--", '" OR 1=1 --'])
def test_sql_injection_in_login(client, payload):
    assert client.post(LOGIN, json={"username": payload, "password": payload}).status_code == 422
    assert client.post(LOGIN, json={"username": "admin", "password": payload}).status_code == 401
    assert login(client)  # the table is still there


# A04 Insecure design / A07 Identification and authentication failures
def test_login_is_rate_limited(client, settings):
    settings.limit_login = "3/minute"
    attempt = {"username": "admin", "password": "wrong-password-here"}
    codes = [client.post(LOGIN, json=attempt).status_code for _ in range(5)]
    assert codes == [401, 401, 401, 429, 429]
    assert int(client.post(LOGIN, json=attempt).headers["retry-after"]) > 0


def test_unknown_user_and_wrong_password_look_the_same(client):
    a = client.post(LOGIN, json={"username": "nobody", "password": "wrong-password-here"})
    b = client.post(LOGIN, json={"username": "admin", "password": "wrong-password-here"})
    assert (a.status_code, a.json()) == (b.status_code, b.json())


def test_refresh_cookie_flags(client):
    response = client.post(LOGIN, json={"username": "admin", "password": ADMIN_PASSWORD})
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=strict" in cookie and "path=/api/v1/auth" in cookie


def test_refresh_needs_the_csrf_header(client):
    login(client)
    assert client.post("/api/v1/auth/refresh").status_code == 403
    assert client.post("/api/v1/auth/refresh", headers=CSRF).status_code == 200


def test_reusing_a_refresh_token_ends_every_session(client):
    login(client)
    stolen = client.cookies.get("refresh_token")
    assert client.post("/api/v1/auth/refresh", headers=CSRF).status_code == 200
    current = client.cookies.get("refresh_token")
    for token in (stolen, current):
        client.cookies.clear()
        client.cookies.set("refresh_token", token)
        assert client.post("/api/v1/auth/refresh", headers=CSRF).status_code == 401


def test_logout_revokes_the_session(client):
    login(client)
    token = client.cookies.get("refresh_token")
    assert client.post("/api/v1/auth/logout", headers=CSRF).status_code == 204
    client.cookies.set("refresh_token", token)
    assert client.post("/api/v1/auth/refresh", headers=CSRF).status_code == 401


# A05 Security misconfiguration
def test_security_headers(client):
    headers = client.get("/healthz").headers
    assert headers["x-content-type-options"] == "nosniff"
    assert headers["x-frame-options"] == "DENY"
    assert "default-src 'none'" in headers["content-security-policy"]
    assert headers["cache-control"] == "no-store"
    assert headers["x-request-id"]


def test_cors_and_host_allowlists(client):
    preflight = {"Origin": "https://evil.example", "Access-Control-Request-Method": "POST"}
    assert "access-control-allow-origin" not in client.options(LOGIN, headers=preflight).headers
    assert client.get("/healthz", headers={"Host": "evil.example"}).status_code == 400


def test_oversized_bodies_are_refused(client):
    assert client.post(LOGIN, content=b"x" * 12_100_000).status_code == 413

    def chunks():
        for _ in range(13):
            yield b"x" * 1_000_000

    assert client.post(LOGIN, content=chunks()).status_code == 413


def test_hostile_request_id_is_replaced(client):
    response = client.get("/healthz", headers={"X-Request-ID": "a b<script>"})
    assert "<" not in response.headers["x-request-id"]


# A09 Logging and monitoring failures
def test_security_events_are_audited(client, admin):
    client.post(LOGIN, json={"username": "admin", "password": "wrong-password-here"})
    actions = {e["action"] for e in client.get("/api/v1/audit", headers=admin).json()}
    assert {"login", "login_failed"} <= actions


def send_packed(client, body: bytes, encoding="gzip"):
    headers = {"Content-Type": "application/json", "Content-Encoding": encoding}
    return client.post(LOGIN, content=body, headers=headers)


def test_a_compressed_body_is_read(client):
    body = json.dumps({"username": "admin", "password": ADMIN_PASSWORD}).encode()

    assert send_packed(client, gzip.compress(body)).status_code == 200


def test_a_small_body_that_unpacks_to_a_huge_one_is_refused(client):
    bomb = gzip.compress(b" " * 100_000_000)
    assert len(bomb) < 200_000

    assert send_packed(client, bomb).status_code == 413


@pytest.mark.parametrize(
    ("body", "encoding"),
    [(b"not gzip", "gzip"), (gzip.compress(b"{}")[:-4], "gzip"), (b"{}", "br")],
)
def test_a_body_that_cannot_be_unpacked_is_explained(client, body, encoding):
    response = send_packed(client, body, encoding)

    assert response.status_code == 400 and "could not be read" in response.json()["message"]
