"""Interfaces the services depend on (dependency inversion).

Each is deliberately small: a service asks only for what it uses.
"""

from datetime import datetime
from typing import Protocol

from .entities import ApiKey, AuditEvent, Check, Page, Role, SecondFactor, Severity, User


class UserRepository(Protocol):
    def get(self, user_id: int) -> User | None: ...
    def get_by_username(self, username: str) -> User | None: ...
    def add(self, username: str, password_hash: str, role: Role) -> User: ...
    def all(self) -> list[User]: ...
    def taken(self, username: str) -> bool:
        """Whether the name is in use, ignoring capitals."""

    def set_password(self, user_id: int, password_hash: str) -> None: ...
    def set_active(self, user_id: int, active: bool) -> None: ...


class AccountStore(Protocol):
    def recovery_digest(self, user_id: int) -> str | None: ...
    def set_recovery_digest(self, user_id: int, digest: str) -> None: ...
    def erase(self, user: User) -> None:
        """Delete the account and everything recorded under it, all or nothing."""


class SecondFactorStore(Protocol):
    def get(self, user_id: int) -> SecondFactor | None: ...
    def put(self, user_id: int, factor: SecondFactor) -> None: ...
    def use(self, user_id: int, step: int) -> bool:
        """Record a step as used, which also confirms the app. False if it already was."""

    def remove(self, user_id: int) -> None: ...


class ApiKeyStore(Protocol):
    def add(self, user_id: int, name: str, prefix: str, digest: str) -> ApiKey: ...
    def list(self, user_id: int) -> list[ApiKey]: ...
    def find(self, digest: str) -> tuple[ApiKey, int] | None:
        """The key and whose it is."""

    def touch(self, key_id: int, at: datetime) -> None: ...
    def remove(self, user_id: int, key_id: int) -> bool: ...
    def remove_all(self, user_id: int) -> None: ...


class RefreshTokenStore(Protocol):
    def add(self, digest: str, user_id: int, expires_at: datetime) -> None: ...

    def consume(self, digest: str) -> tuple[int | None, bool]:
        """Revoke a token. Returns (user id, whether it was already revoked)."""

    def revoke_all(self, user_id: int) -> None: ...


class CheckRepository(Protocol):
    def add(self, check: Check) -> Check: ...
    def search(
        self, open_only: bool, severity: Severity | None, offset: int, limit: int, asset: str | None = None
    ) -> Page[Check]:
        """Open and most urgent first when ``open_only``, otherwise newest first."""

    def resolve(self, check_id: int, done: bool, note: str) -> Check | None:
        """None if there is no such check to be seen."""

    def remove(self, check_id: int) -> bool: ...
    def tally(self) -> dict[str, int]:
        """Open checks by severity."""


class AuditLog(Protocol):
    def record(self, event: AuditEvent) -> None: ...
    def recent(self, limit: int, actor: str | None = None) -> list[AuditEvent]: ...


class PasswordHasher(Protocol):
    def hash(self, password: str) -> str: ...
    def verify(self, password_hash: str | None, password: str) -> bool: ...


class RateLimiter(Protocol):
    def check(self, key: str, rule: str) -> int:
        """Count one hit. Returns 0 if allowed, else seconds until retry."""
