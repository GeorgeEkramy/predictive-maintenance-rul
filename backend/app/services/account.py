"""What people do with their own account: sign up, get back in, change it, delete it."""

import hmac

from ..core.errors import AuthenticationError, ConflictError, InvalidInputError, PermissionDeniedError
from ..core.security import new_recovery_code, recovery_digest
from ..domain.entities import DEMO_USERNAME, ApiKey, AuditEvent, Principal, Role, User
from ..domain.ports import (
    AccountStore,
    ApiKeyStore,
    AuditLog,
    PasswordHasher,
    RefreshTokenStore,
    SecondFactorStore,
    UserRepository,
)
from .api_keys import ApiKeyService
from .auth import AuthService, Session
from .second_factor import SecondFactorService


class AccountService:
    def __init__(
        self,
        users: UserRepository,
        accounts: AccountStore,
        refresh_tokens: RefreshTokenStore,
        hasher: PasswordHasher,
        auth: AuthService,
        audit: AuditLog,
        second: SecondFactorService,
        factors: SecondFactorStore,
        keys: ApiKeyService,
        key_store: ApiKeyStore,
        reserved: set[str],
    ):
        self._users, self._accounts, self._refresh = users, accounts, refresh_tokens
        self._hasher, self._auth, self._audit = hasher, auth, audit
        self._second, self._factors = second, factors
        self._keys, self._key_store = keys, key_store
        self._reserved = {name.lower() for name in reserved | {DEMO_USERNAME}}

    def register(self, username: str, password: str, ip: str) -> tuple[Session, str]:
        """A new analyst account, signed in, and the code that can reset its password."""
        if username.lower() in self._reserved or self._users.taken(username):
            raise ConflictError("That username is already taken. Choose another one.")
        _not_the_name(username, password)
        user = self._users.add(username, self._hasher.hash(password), Role.ANALYST)
        self._audit.record(AuditEvent(username, "registered", ip=ip))
        return self._auth.open_session(user), self._issue_code(user)

    def reset_password(self, username: str, code: str, new_password: str, ip: str) -> tuple[Session, str]:
        """The code works once: a new one comes back with the session."""
        user = self._users.get_by_username(username)
        stored = self._accounts.recovery_digest(user.id) if user else None
        matches = hmac.compare_digest(stored or "", recovery_digest(code))
        if not (user and user.active and stored and matches):
            self._audit.record(AuditEvent(username, "reset_failed", ip=ip))
            raise AuthenticationError("The username or recovery code is not correct.")
        self._set_password(user, new_password)
        self._factors.remove(user.id)  # the way back in for someone who has lost their phone
        self._key_store.remove_all(user.id)  # whoever got in may have made keys
        self._audit.record(AuditEvent(user.username, "password_reset", ip=ip))
        return self._auth.open_session(user), self._issue_code(user)

    def change_password(self, caller: Principal, current: str, new: str, ip: str) -> Session:
        user = self._proven(caller, current)
        self._set_password(user, new)
        self._audit.record(AuditEvent(user.username, "password_changed", ip=ip))
        return self._auth.open_session(user)

    def replace_recovery_code(self, caller: Principal, password: str) -> str:
        user = self._proven(caller, password)
        self._audit.record(AuditEvent(user.username, "recovery_code_replaced"))
        return self._issue_code(user)

    def start_two_step(self, caller: Principal, password: str) -> tuple[str, str]:
        return self._second.start(self._proven(caller, password))

    def confirm_two_step(self, caller: Principal, code: str) -> None:
        self._second.confirm(self._users.get(caller.id), code)

    def stop_two_step(self, caller: Principal, password: str, code: str) -> None:
        self._second.turn_off(self._proven(caller, password), code)

    def create_key(self, caller: Principal, password: str, name: str) -> tuple[ApiKey, str]:
        return self._keys.create(self._proven(caller, password), name)

    def delete(self, caller: Principal, password: str, ip: str) -> None:
        user = self._proven(caller, password)
        if user.role is Role.ADMIN:
            raise PermissionDeniedError("An administrator account cannot be deleted here.")
        self._accounts.erase(user)
        self._audit.record(AuditEvent(user.username, "account_deleted", ip=ip))

    def _proven(self, caller: Principal, password: str) -> User:
        """The caller's own account, after they have typed its password again."""
        if caller.username == DEMO_USERNAME:  # shared: no visitor may take it over or remove it
            raise PermissionDeniedError("The demo account cannot be changed. Create your own account.")
        user = self._users.get(caller.id)
        if not self._hasher.verify(user.password_hash if user else None, password):
            raise InvalidInputError("The current password is not correct.")
        return user

    def _set_password(self, user: User, password: str) -> None:
        """Every other device is signed out."""
        _not_the_name(user.username, password)
        self._users.set_password(user.id, self._hasher.hash(password))
        self._refresh.revoke_all(user.id)

    def _issue_code(self, user: User) -> str:
        code = new_recovery_code()
        self._accounts.set_recovery_digest(user.id, recovery_digest(code))
        return code


def _not_the_name(username: str, password: str) -> None:
    if password.lower() == username.lower():
        raise InvalidInputError("Choose a password that is not your username.")
