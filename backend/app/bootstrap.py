"""Create tables and the first administrator. Safe to run repeatedly and concurrently.

``python -m app.bootstrap`` runs it once before the web workers start.
"""

import logging
import secrets

from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import sessionmaker

from .core.config import Settings, get_settings
from .core.security import Argon2Hasher
from .domain.entities import DEMO_USERNAME, Role
from .domain.ports import PasswordHasher
from .infrastructure.db import build_sessions, create_schema
from .infrastructure.repositories import SqlUserRepository

logger = logging.getLogger(__name__)


def run(settings: Settings, sessions: sessionmaker, hasher: PasswordHasher) -> None:
    try:
        create_schema(sessions)
    except DBAPIError:  # which subclass depends on how far the other worker had got
        create_schema(sessions)  # another worker created a table first
    password = settings.admin_password.get_secret_value()
    with sessions() as session:
        users = SqlUserRepository(session)

        def ensure(username: str, secret: str, role: Role) -> None:
            if users.get_by_username(username):
                return
            try:
                users.add(username, hasher.hash(secret), role)
            except IntegrityError:
                session.rollback()

        if settings.demo:  # nobody is told this password: visitors enter without one
            ensure(DEMO_USERNAME, secrets.token_urlsafe(32), Role.ANALYST)
        if len(password) >= 12:
            ensure(settings.admin_username, password, Role.ADMIN)
        elif not users.get_by_username(settings.admin_username):
            logger.warning("no administrator created: set FORESIGHT_ADMIN_PASSWORD (12+ characters)")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    config = get_settings()
    run(config, build_sessions(config.database_url), Argon2Hasher())
