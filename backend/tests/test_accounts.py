"""Self-service accounts: each person gets in, gets back in, and sees only what is theirs."""

import pytest
from conftest import ADMIN_PASSWORD, CSRF, add_check, login
from fastapi.testclient import TestClient

from app.main import create_app

PASSWORD = "a-long-enough-password"
AUTH = "/api/v1/auth"
CHECKS = "/api/v1/checks"


@pytest.fixture
def site(settings):
    open_site = settings.model_copy(update={"signup": True, "demo": True, "limit_signup": "50/hour"})
    with TestClient(create_app(open_site)) as client:
        yield client


def register(site, name="mona", password=PASSWORD):
    response = site.post(f"{AUTH}/register", json={"username": name, "password": password}, headers=CSRF)
    assert response.status_code == 201, response.text
    body = response.json()
    return {"Authorization": f"Bearer {body['access_token']}"}, body["recovery_code"]


def test_signing_up_gives_an_analyst_session_and_a_code_shown_once(site):
    who, code = register(site)
    assert len(code.replace("-", "")) == 20
    assert site.get(f"{AUTH}/me", headers=who).json() == {"username": "mona", "role": "analyst"}
    assert site.post(f"{AUTH}/refresh", headers=CSRF).json()["recovery_code"] is None


def test_each_account_sees_and_changes_only_its_own_checks(site):
    mona, _ = register(site, "mona")
    omar, _ = register(site, "omar")
    hers = add_check(site, "mona")
    add_check(site, "omar")

    assert [c["id"] for c in site.get(CHECKS, headers=mona).json()["items"]] == [hers]
    assert site.get(f"{CHECKS}/summary", headers=mona).json() == {"ok": 0, "watch": 0, "high": 1}
    assert "omar" not in site.get(f"{CHECKS}/export.csv", headers=mona).text
    done = {"done": True}
    assert site.patch(f"{CHECKS}/{hers}", json=done, headers=omar).status_code == 404  # not "forbidden"
    assert site.delete(f"{CHECKS}/{hers}", headers=omar).status_code == 404
    assert site.get(CHECKS, headers=login(site)).json()["total"] == 2  # the administrator


def test_the_to_do_list_holds_what_is_not_done_most_urgent_first(site):
    who, _ = register(site)
    watch = add_check(site, "mona", "watch")
    high = add_check(site, "mona", "high")
    add_check(site, "mona", "ok")
    newest = add_check(site, "mona", "watch")

    def open_ids():
        page = site.get(CHECKS, params={"open_only": True}, headers=who).json()
        return [c["id"] for c in page["items"]]

    assert open_ids() == [high, newest, watch]
    fixed = site.patch(f"{CHECKS}/{high}", json={"done": True, "note": "new bearing"}, headers=who).json()
    assert fixed["done_at"] and fixed["note"] == "new bearing"
    assert open_ids() == [newest, watch]
    assert site.patch(f"{CHECKS}/{high}", json={"done": False}, headers=who).json()["done_at"] is None
    assert site.delete(f"{CHECKS}/{watch}", headers=who).status_code == 204
    assert open_ids() == [high, newest]


def test_a_spreadsheet_cannot_be_made_to_run_an_asset_name(site):
    who, _ = register(site)
    add_check(site, "mona", asset="=HYPERLINK(1)")

    assert "'=HYPERLINK(1)" in site.get(f"{CHECKS}/export.csv", headers=who).text


def test_names_cannot_be_taken_over(site):
    register(site, "mona")
    for name in ("Mona", "ADMIN", "Demo-Visitor"):
        response = site.post(f"{AUTH}/register", json={"username": name, "password": PASSWORD}, headers=CSRF)
        assert response.status_code == 409, name


def test_signing_up_needs_the_server_to_allow_it_and_the_app_to_ask(client, site):
    body = {"username": "mona", "password": PASSWORD}
    assert client.post(f"{AUTH}/register", json=body, headers=CSRF).status_code == 403
    assert site.post(f"{AUTH}/register", json=body).status_code == 403  # another website


def test_the_recovery_code_resets_the_password_once_and_ends_other_sessions(site):
    _, code = register(site)
    stolen = site.cookies["refresh_token"]
    site.cookies.clear()
    wrong = {"username": "mona", "recovery_code": "AAAAA-AAAAA-AAAAA-AAAAA", "new_password": PASSWORD + "2"}
    unknown = wrong | {"username": "nobody"}
    answers = [site.post(f"{AUTH}/reset", json=body, headers=CSRF) for body in (wrong, unknown)]
    assert [a.status_code for a in answers] == [401, 401]
    assert answers[0].json() == answers[1].json()  # does not say which names exist

    right = wrong | {"recovery_code": code.lower().replace("-", " ")}
    done = site.post(f"{AUTH}/reset", json=right, headers=CSRF)

    assert done.status_code == 200 and done.json()["recovery_code"] != code
    assert site.post(f"{AUTH}/reset", json=right, headers=CSRF).status_code == 401
    login(site, "mona", PASSWORD + "2")
    site.cookies.set("refresh_token", stolen)
    assert site.post(f"{AUTH}/refresh", headers=CSRF).status_code == 401


def test_changing_the_password_needs_the_old_one(site):
    who, _ = register(site)
    body = {"current_password": "not-the-password", "new_password": PASSWORD + "2"}
    assert site.post(f"{AUTH}/password", json=body, headers=who).status_code == 422

    body["current_password"] = PASSWORD
    assert site.post(f"{AUTH}/password", json=body, headers=who).status_code == 200
    login(site, "mona", PASSWORD + "2")


def test_deleting_an_account_erases_its_checks_and_stops_its_tokens(site):
    who, _ = register(site)
    add_check(site, "mona")

    assert site.post(f"{AUTH}/delete", json={"password": PASSWORD}, headers=who).status_code == 204

    assert site.get(CHECKS, headers=who).status_code == 401
    assert site.get(CHECKS, headers=login(site)).json()["total"] == 0
    again, _ = register(site)  # the name is free again, and starts empty
    assert site.get(CHECKS, headers=again).json()["total"] == 0


def test_the_demo_and_the_administrator_cannot_be_taken_apart(site):
    demo = site.post(f"{AUTH}/demo", headers=CSRF).json()["access_token"]
    visitor = {"Authorization": f"Bearer {demo}"}
    change = {"current_password": "x", "new_password": PASSWORD}
    assert site.post(f"{AUTH}/password", json=change, headers=visitor).status_code == 403
    for path in ("delete", "recovery-code"):
        assert site.post(f"{AUTH}/{path}", json={"password": "x"}, headers=visitor).status_code == 403

    body = {"password": ADMIN_PASSWORD}
    assert site.post(f"{AUTH}/delete", json=body, headers=login(site)).status_code == 403


def test_sign_ups_are_rate_limited(settings):
    narrow = settings.model_copy(update={"signup": True, "limit_signup": "2/hour"})
    with TestClient(create_app(narrow)) as client:
        codes = [
            client.post(
                f"{AUTH}/register", json={"username": f"user{i}", "password": PASSWORD}, headers=CSRF
            ).status_code
            for i in range(3)
        ]
    assert codes == [201, 201, 429]


def test_an_administrator_turns_an_account_off_and_on(site):
    admin, (who, _) = login(site), register(site)

    def number(name):
        return next(u["id"] for u in site.get("/api/v1/users", headers=admin).json() if u["username"] == name)

    def turn(active, headers=admin, account=None):
        account = account or number("mona")
        return site.patch(f"/api/v1/users/{account}", json={"active": active}, headers=headers)

    def sign_in():
        return site.post(f"{AUTH}/login", json={"username": "mona", "password": PASSWORD}).status_code

    assert turn(False).json()["active"] is False
    assert site.get(CHECKS, headers=who).status_code == 401
    assert site.post(f"{AUTH}/refresh", headers=CSRF).status_code == 401
    assert sign_in() == 401
    assert turn(True).status_code == 200
    assert sign_in() == 200
    assert turn(False, headers=who, account=1).status_code == 403  # only an administrator may
    assert turn(False, account=number("admin")).status_code == 422
    assert turn(False, account=9999).status_code == 404


def test_a_key_is_shown_once_and_cannot_manage_the_account(site):
    who, _ = register(site)
    made = site.post(f"{AUTH}/keys", json={"name": "sensor box", "password": PASSWORD}, headers=who)
    assert made.status_code == 201
    key = {"Authorization": f"Bearer {made.json()['key']}"}
    for method, path in (("get", CHECKS), ("get", f"{AUTH}/keys"), ("get", "/api/v1/users")):
        assert site.request(method, path, headers=key).status_code == 403, path
    [listed] = site.get(f"{AUTH}/keys", headers=who).json()
    assert "key" not in listed and made.json()["key"].startswith(listed["prefix"])
    assert site.delete(f"{AUTH}/keys/{listed['id']}", headers=who).status_code == 204
    assert site.get(CHECKS, headers=key).status_code == 403
