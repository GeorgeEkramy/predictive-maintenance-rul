"""Two-step sign-in: the codes are the standard ones, work once, and the secret is not readable at rest."""

import base64

import pytest
from conftest import CSRF
from fastapi.testclient import TestClient
from test_accounts import AUTH, PASSWORD, register

from app.core import security
from app.core.security import SecretBox, totp
from app.main import create_app


@pytest.fixture
def clock(monkeypatch):
    """Time that only moves when told, so codes can be chosen exactly."""
    now = [1_800_000_000.0]
    monkeypatch.setattr(security.time, "time", lambda: now[0])
    return now


@pytest.fixture
def site(settings):
    open_site = settings.model_copy(update={"signup": True, "demo": True, "limit_signup": "50/hour"})
    with TestClient(create_app(open_site)) as client:
        yield client


def code(secret: str, offset: int = 0) -> str:
    return totp(secret, int(security.time.time()) // 30 + offset)


def turned_on(site, clock) -> tuple[dict, str, str]:
    who, recovery = register(site)
    setup = site.post(f"{AUTH}/two-step/start", json={"password": PASSWORD}, headers=who).json()
    assert setup["qr"].startswith("data:image/svg+xml") and setup["secret"] in setup["uri"]
    assert setup["uri"].startswith("otpauth://totp/Foresight%3A")
    assert setup["uri"].endswith("&issuer=Foresight")
    confirm = site.post(f"{AUTH}/two-step/confirm", json={"code": code(setup["secret"])}, headers=who)
    assert confirm.status_code == 204, confirm.text
    clock[0] += 30  # the confirming code is spent
    return who, setup["secret"], recovery


def sign_in(site, **extra):
    return site.post(f"{AUTH}/login", json={"username": "mona", "password": PASSWORD, **extra})


def test_the_codes_are_the_standard_ones():
    secret = base64.b32encode(b"12345678901234567890").decode()  # RFC 6238, appendix B
    for when, expected in ((59, "287082"), (1111111109, "081804"), (2000000000, "279037")):
        assert totp(secret, when // 30) == expected


def test_sign_in_asks_for_a_code_and_takes_each_once(site, clock):
    who, secret, _ = turned_on(site, clock)
    assert site.get(f"{AUTH}/two-step", headers=who).json() == {"enabled": True}

    asked = sign_in(site)
    assert asked.status_code == 401 and asked.json()["values"] == {"needs": "code"}
    wrong = "000000" if code(secret) != "000000" else "111111"
    assert sign_in(site, code=wrong).status_code == 422
    assert sign_in(site, code=code(secret)).status_code == 200
    assert sign_in(site, code=code(secret)).status_code == 422  # the same code again
    clock[0] += 60
    assert sign_in(site, code=code(secret, -1)).status_code == 200  # a phone clock a little behind
    assert sign_in(site, code=code(secret, -3)).status_code == 422


def test_a_wrong_password_never_reveals_that_a_code_is_wanted(site, clock):
    turned_on(site, clock)
    body = {"username": "mona", "password": "not-the-password-at-all"}
    answer = site.post(f"{AUTH}/login", json=body)
    assert answer.status_code == 401 and not answer.json()["values"]


def test_tries_at_a_code_are_limited_per_account(site, clock):
    _, secret, _ = turned_on(site, clock)
    site.app.state.settings.limit_second_factor = "3/day"
    site.app.state.settings.limit_login = "100/minute"
    wrong = "000000" if code(secret) != "000000" else "111111"
    answers = [sign_in(site, code=wrong).status_code for _ in range(4)]
    assert answers[-1] == 429
    assert sign_in(site, code=code(secret)).status_code == 429  # even the right one now has to wait


def test_turning_it_off_needs_the_password_and_a_code(site, clock):
    who, secret, _ = turned_on(site, clock)
    off = f"{AUTH}/two-step/off"
    assert (
        site.post(
            off, json={"password": "wrong-password-here", "code": code(secret)}, headers=who
        ).status_code
        == 422
    )
    assert site.post(off, json={"password": PASSWORD, "code": code(secret)}, headers=who).status_code == 204
    assert sign_in(site).status_code == 200


def test_the_recovery_code_is_the_way_back_without_the_phone(site, clock):
    _, _, recovery = turned_on(site, clock)
    body = {"username": "mona", "recovery_code": recovery, "new_password": PASSWORD}
    assert site.post(f"{AUTH}/reset", json=body, headers=CSRF).status_code == 200
    assert sign_in(site).status_code == 200


def test_the_secret_is_encrypted_at_rest_and_the_demo_cannot_use_it(site, clock):
    _, secret, _ = turned_on(site, clock)
    with site.app.state.sessions() as session:
        from app.infrastructure.db import SecondFactorRow

        stored = session.query(SecondFactorRow).one().sealed_secret
    assert secret not in stored
    assert SecretBox("another-key").open(stored) is None

    demo = site.post(f"{AUTH}/demo", headers=CSRF).json()["access_token"]
    body = {"password": "anything-at-all-here"}
    answer = site.post(f"{AUTH}/two-step/start", json=body, headers={"Authorization": f"Bearer {demo}"})
    assert answer.status_code == 403
