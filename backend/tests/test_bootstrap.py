import pytest
from sqlalchemy.exc import IntegrityError, OperationalError, ProgrammingError

from app import bootstrap
from app.core.config import Settings
from app.core.security import Argon2Hasher
from app.infrastructure.db import build_sessions


@pytest.mark.parametrize("error", [IntegrityError, OperationalError, ProgrammingError])
def test_startup_survives_another_replica_creating_the_tables_first(error, monkeypatch, tmp_path):
    calls = []
    real = bootstrap.create_schema

    def lose_the_race_once(sessions):
        calls.append(1)
        if len(calls) == 1:
            raise error("CREATE TABLE users", {}, Exception("already exists"))
        real(sessions)

    monkeypatch.setattr(bootstrap, "create_schema", lose_the_race_once)
    sessions = build_sessions(f"sqlite:///{tmp_path}/race.db")
    bootstrap.run(Settings(jwt_secret="s" * 32), sessions, Argon2Hasher())
    assert len(calls) == 2
