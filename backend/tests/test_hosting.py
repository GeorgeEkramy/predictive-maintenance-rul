"""One public container: the app serves its web pages, takes a hosted database address, offers a demo."""

import pytest
from conftest import CSRF
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


@pytest.fixture
def hosted(settings, tmp_path):
    web = tmp_path / "web"
    (web / "assets").mkdir(parents=True)
    (web / "index.html").write_text('<div id="root"></div>')
    (web / "assets" / "app-1a2b.js").write_text("console.log(1)")
    (tmp_path / "secret.txt").write_text("not for visitors")
    public = settings.model_copy(update={"static_dir": str(web), "demo": True})
    with TestClient(create_app(public)) as client:
        yield client


def test_pages_and_deep_links_come_with_the_page_policy(hosted):
    for path in ("/", "/history"):
        response = hosted.get(path)
        assert response.status_code == 200 and 'id="root"' in response.text
        assert "script-src 'self'" in response.headers["Content-Security-Policy"]
        assert response.headers["Cache-Control"] == "no-cache"
    assert "immutable" in hosted.get("/assets/app-1a2b.js").headers["Cache-Control"]


def test_what_is_missing_stays_missing(hosted):
    assert hosted.get("/assets/gone.js").status_code == 404
    missing = hosted.get("/api/v1/nothing-here")
    assert missing.status_code == 404 and missing.json()["message"]
    assert missing.headers["Content-Security-Policy"].startswith("default-src 'none'")


def test_nothing_outside_the_web_folder_or_internal_is_served(hosted):
    for path in ("/../secret.txt", "/%2e%2e/secret.txt", "/..%5csecret.txt"):
        assert "not for visitors" not in hosted.get(path).text
    assert "http_requests_total" not in hosted.get("/metrics").text


def test_a_visitor_enters_the_demo_as_an_analyst_only(hosted):
    assert hosted.get("/api/v1/auth/options").json() == {"demo": True, "signup": False}
    assert hosted.post("/api/v1/auth/demo").status_code == 403  # another site cannot do it for someone

    session = hosted.post("/api/v1/auth/demo", headers=CSRF).json()
    assert session["role"] == "analyst"
    token = {"Authorization": f"Bearer {session['access_token']}"}
    new_user = {"username": "intruder", "password": "a-long-enough-password", "role": "admin"}
    assert hosted.post("/api/v1/users", json=new_user, headers=token).status_code == 403


def test_a_visitor_reads_the_admin_screens_without_seeing_other_people(hosted):
    hosted.post("/api/v1/auth/login", json={"username": "admin", "password": "a-mistyped-secret"})
    session = hosted.post("/api/v1/auth/demo", headers=CSRF).json()
    token = {"Authorization": f"Bearer {session['access_token']}"}

    users = hosted.get("/api/v1/users", headers=token).json()
    assert [u["username"] for u in users] == ["demo-visitor"]  # not even the administrator's name
    events = hosted.get("/api/v1/audit", headers=token).json()
    assert events and all(e["ip"] == "" and e["actor"] == "demo-visitor" for e in events)


def test_the_demo_is_closed_unless_asked_for(client):
    assert client.get("/api/v1/auth/options").json() == {"demo": False, "signup": False}
    assert client.post("/api/v1/auth/demo", headers=CSRF).status_code == 404


@pytest.mark.parametrize("scheme", ["postgres", "postgresql", "postgresql+psycopg"])
def test_a_hosted_database_address_works_as_given(scheme):
    given = f"{scheme}://user:pass@host.example/db?sslmode=require"
    url = Settings(_env_file=None, database_url=given).database_url
    assert url == "postgresql+psycopg://user:pass@host.example/db?sslmode=require"
