import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.domain.entities import Check, Kind, Severity
from app.infrastructure.repositories import SqlCheckRepository
from app.main import create_app

ADMIN_PASSWORD = "correct-horse-battery-staple"
ANALYST_PASSWORD = "another-long-passphrase"
CSRF = {"X-Requested-With": "foresight"}
TEST_KEY = "k" * 48  # signs the tokens of the tests only


@pytest.fixture
def settings(tmp_path):
    return Settings(
        _env_file=None,
        environment="test",
        database_url=f"sqlite:///{tmp_path / 'test.db'}",
        artifacts_dir=str(tmp_path),
        jwt_secret=TEST_KEY,
        admin_password=ADMIN_PASSWORD,
        limit_login="50/minute",
    )


@pytest.fixture
def client(settings):
    with TestClient(create_app(settings)) as test_client:
        yield test_client


def add_check(client, owner: str, severity: str = "high", asset: str = "pump 1") -> int:
    """A check as a module would record it."""
    with client.app.state.sessions() as session:
        check = Check(Kind.DISK, asset, Severity(severity), {"probability": 0.4}, owner)
        return SqlCheckRepository(session).add(check).id


def login(client, username="admin", password=ADMIN_PASSWORD) -> dict:
    response = client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture
def admin(client):
    return login(client)


@pytest.fixture
def analyst(client, admin):
    body = {"username": "analyst", "password": ANALYST_PASSWORD, "role": "analyst"}
    assert client.post("/api/v1/users", json=body, headers=admin).status_code == 201
    return login(client, "analyst", ANALYST_PASSWORD)
