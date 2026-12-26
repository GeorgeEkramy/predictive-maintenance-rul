"""Two-step sign-in: after the password, a code from an authenticator app (TOTP, RFC 6238)."""

from urllib.parse import quote

from ..core.errors import AuthenticationError, ConflictError, InvalidInputError, RateLimitedError
from ..core.security import SecretBox, new_totp_secret, totp_step
from ..domain.entities import AuditEvent, SecondFactor, User
from ..domain.ports import AuditLog, RateLimiter, SecondFactorStore

ISSUER = "Foresight"


class SecondFactorRequired(AuthenticationError):
    """The password was right; the pages ask for the code next."""

    def __init__(self):
        super().__init__("Enter the code from your authenticator app.", needs="code")


class SecondFactorService:
    def __init__(
        self, store: SecondFactorStore, box: SecretBox, limiter: RateLimiter, audit: AuditLog, limit: str
    ):
        self._store, self._box, self._limiter = store, box, limiter
        self._audit, self._limit = audit, limit

    def enabled(self, user_id: int) -> bool:
        factor = self._store.get(user_id)
        return bool(factor and factor.confirmed)

    def check(self, user: User, code: str | None, ip: str = "") -> None:
        """For sign-in, once the password has been verified. Accounts without an app pass."""
        factor = self._store.get(user.id)
        if not factor or not factor.confirmed:
            return
        if not code:
            raise SecondFactorRequired()
        try:
            self._accept(user, factor, code)
        except InvalidInputError:
            self._audit.record(AuditEvent(user.username, "login_failed", "wrong code", ip=ip))
            raise

    def start(self, user: User) -> tuple[str, str]:
        """A new secret, and the address an authenticator app reads it from. Not in use until confirmed."""
        if self.enabled(user.id):
            raise ConflictError("Two-step sign-in is already on.")
        secret = new_totp_secret()
        self._store.put(user.id, SecondFactor(self._box.seal(secret)))
        label = quote(f"{ISSUER}:{user.username}")
        return secret, f"otpauth://totp/{label}?secret={secret}&issuer={ISSUER}"

    def confirm(self, user: User, code: str) -> None:
        """A first right code proves the app has the secret; from now on sign-ins ask for one."""
        factor = self._store.get(user.id)
        if not factor or factor.confirmed:
            raise ConflictError("Start setting up two-step sign-in first.")
        self._accept(user, factor, code)
        self._audit.record(AuditEvent(user.username, "two_step_on"))

    def turn_off(self, user: User, code: str) -> None:
        factor = self._store.get(user.id)
        if factor and factor.confirmed:
            self._accept(user, factor, code)
            self._store.remove(user.id)
            self._audit.record(AuditEvent(user.username, "two_step_off"))

    def _accept(self, user: User, factor: SecondFactor, code: str) -> None:
        """A six-digit code is short, so tries are few, and each code works once."""
        wait = self._limiter.check(f"second-factor:{user.id}", self._limit)
        if wait:
            raise RateLimitedError(headers={"Retry-After": str(wait)})
        secret = self._box.open(factor.sealed_secret)
        if secret is None:  # the server's key has changed since it was stored
            raise AuthenticationError(
                "Your authenticator app can no longer be checked here. "
                "Reset your password with your recovery code to turn it off."
            )
        step = totp_step(secret, code, after=factor.last_step)
        if step is None or not self._store.use(user.id, step):
            raise InvalidInputError(
                "That code is not right or has been used. Wait for the next one and try again."
            )
