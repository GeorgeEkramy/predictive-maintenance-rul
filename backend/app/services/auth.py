"""Login, session rotation and user management."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from ..core.errors import AuthenticationError, ConflictError, InvalidInputError, NotFoundError
from ..core.security import TokenService, new_refresh_token, token_digest
from ..domain.entities import DEMO_USERNAME, AuditEvent, Principal, Role, User
from ..domain.ports import AuditLog, PasswordHasher, RefreshTokenStore, UserRepository
from .second_factor import SecondFactorService


@dataclass(frozen=True)
class Session:
    user: User
    access_token: str
    refresh_token: str


class AuthService:
    def __init__(
        self,
        users: UserRepository,
        refresh_tokens: RefreshTokenStore,
        hasher: PasswordHasher,
        tokens: TokenService,
        audit: AuditLog,
        second: SecondFactorService,
        refresh_days: int,
    ):
        self._users, self._refresh, self._hasher = users, refresh_tokens, hasher
        self._tokens, self._audit, self._second = tokens, audit, second
        self._refresh_lifetime = timedelta(days=refresh_days)

    def login(self, username: str, password: str, ip: str, code: str | None = None) -> Session:
        user = self._users.get_by_username(username)
        valid = self._hasher.verify(user.password_hash if user else None, password)
        if not (valid and user and user.active):
            self._audit.record(AuditEvent(username, "login_failed", ip=ip))
            raise AuthenticationError("The username or password is not correct.")
        self._second.check(user, code, ip)
        self._audit.record(AuditEvent(username, "login", ip=ip))
        return self.open_session(user)

    def demo_login(self, ip: str) -> Session:
        """The shared visitor account. An administrator closes the demo by disabling it."""
        user = self._users.get_by_username(DEMO_USERNAME)
        if not user or not user.active or user.role != Role.ANALYST:
            raise NotFoundError("The demo is not open on this server.")
        self._audit.record(AuditEvent(DEMO_USERNAME, "demo_login", ip=ip))
        return self.open_session(user)

    def refresh(self, refresh_token: str, ip: str) -> Session:
        """Rotate: every refresh token works once. Reuse means it was stolen."""
        user_id, reused = self._refresh.consume(token_digest(refresh_token))
        user = self._users.get(user_id) if user_id is not None else None
        if not user or not user.active:
            raise AuthenticationError("Your session has ended. Please sign in again.")
        if reused:
            self._refresh.revoke_all(user.id)
            self._audit.record(AuditEvent(user.username, "refresh_token_reuse", ip=ip))
            raise AuthenticationError("Your session has ended. Please sign in again.")
        return self.open_session(user)

    def logout(self, refresh_token: str) -> None:
        self._refresh.consume(token_digest(refresh_token))

    def create_user(self, username: str, password: str, role: Role, actor: str) -> User:
        if self._users.get_by_username(username):
            raise ConflictError("That username is already taken. Choose another one.")
        user = self._users.add(username, self._hasher.hash(password), role)
        self._audit.record(AuditEvent(actor, "user_created", f"{username} ({role})"))
        return user

    def set_active(self, user_id: int, active: bool, admin: Principal) -> User:
        """Turning an account off takes effect on its next request, whatever it signed in with."""
        if user_id == admin.id:  # and so there is always one administrator left
            raise InvalidInputError("You cannot turn off your own account.")
        if not (user := self._users.get(user_id)):
            raise NotFoundError
        self._users.set_active(user.id, active)
        if not active:
            self._refresh.revoke_all(user.id)  # turning it on again does not bring old sessions back
        self._audit.record(
            AuditEvent(admin.username, "user_enabled" if active else "user_disabled", user.username)
        )
        return self._users.get(user.id)

    def open_session(self, user: User) -> Session:
        refresh_token = new_refresh_token()
        self._refresh.add(token_digest(refresh_token), user.id, datetime.now(UTC) + self._refresh_lifetime)
        return Session(user, self._tokens.issue(user), refresh_token)
