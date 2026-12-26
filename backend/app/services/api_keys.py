"""Keys for programs: they can run checks, and nothing else."""

from datetime import UTC, datetime, timedelta

from ..core.errors import AuthenticationError, ConflictError, NotFoundError
from ..core.security import SecretBox, new_api_key
from ..domain.entities import ApiKey, AuditEvent, Principal, Role, User
from ..domain.ports import ApiKeyStore, AuditLog, UserRepository

MOST = 5


class ApiKeyService:
    def __init__(self, keys: ApiKeyStore, users: UserRepository, box: SecretBox, audit: AuditLog):
        self._keys, self._users, self._box, self._audit = keys, users, box, audit

    def create(self, user: User, name: str) -> tuple[ApiKey, str]:
        """The key itself is returned once: only its digest is kept."""
        if len(self._keys.list(user.id)) >= MOST:
            raise ConflictError("You already have the most API keys allowed. Delete one first.")
        secret = new_api_key()
        key = self._keys.add(user.id, name, secret[:11], self._box.fingerprint(secret))
        self._audit.record(AuditEvent(user.username, "api_key_created", name))
        return key, secret

    def list(self, user_id: int) -> list[ApiKey]:
        return self._keys.list(user_id)

    def revoke(self, caller: Principal, key_id: int) -> None:
        if not self._keys.remove(caller.id, key_id):
            raise NotFoundError
        self._audit.record(AuditEvent(caller.username, "api_key_revoked", str(key_id)))

    def authenticate(self, secret: str) -> Principal:
        found = self._keys.find(self._box.fingerprint(secret))
        user = self._users.get(found[1]) if found else None
        if not (user and user.active):
            raise AuthenticationError("That API key is not valid. It may have been deleted.")
        key, now = found[0], datetime.now(UTC)
        if not key.last_used_at or now - key.last_used_at > timedelta(minutes=1):
            self._keys.touch(key.id, now)
        # Never more than an analyst, whoever made the key.
        return Principal(user.id, user.username, Role.ANALYST)
