"""Password hashing (Argon2id) and tokens (short-lived JWT + opaque refresh token)."""

import base64
import hashlib
import hmac
import secrets
import time
from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import Argon2Error, InvalidHashError
from cryptography.fernet import Fernet, InvalidToken

from ..domain.entities import Principal, Role, User
from .errors import AuthenticationError

_ALGORITHM = "HS256"  # pinned: never taken from the token header
_ISSUER, _AUDIENCE = "foresight-api", "foresight"


class Argon2Hasher:
    def __init__(self):
        self._hasher = PasswordHasher()
        # Verified when the user does not exist, so timing does not reveal usernames.
        self._decoy = self._hasher.hash(secrets.token_urlsafe(16))

    def hash(self, password: str) -> str:
        return self._hasher.hash(password)

    def verify(self, password_hash: str | None, password: str) -> bool:
        try:
            self._hasher.verify(password_hash or self._decoy, password)
        except (Argon2Error, InvalidHashError):
            return False
        return password_hash is not None


class TokenService:
    def __init__(self, secret: str, access_minutes: int):
        self._secret = secret
        self.access_lifetime = timedelta(minutes=access_minutes)

    def issue(self, user: User) -> str:
        now = datetime.now(UTC)
        claims = {
            "sub": str(user.id),
            "name": user.username,
            "role": user.role.value,
            "iat": now,
            "exp": now + self.access_lifetime,
            "jti": secrets.token_urlsafe(8),
            "iss": _ISSUER,
            "aud": _AUDIENCE,
        }
        return jwt.encode(claims, self._secret, algorithm=_ALGORITHM)

    def verify(self, token: str) -> Principal:
        try:
            claims = jwt.decode(
                token,
                self._secret,
                algorithms=[_ALGORITHM],
                audience=_AUDIENCE,
                issuer=_ISSUER,
                options={"require": ["exp", "iat", "sub", "role", "name"]},
            )
            return Principal(int(claims["sub"]), claims["name"], Role(claims["role"]))
        except (jwt.PyJWTError, ValueError) as error:
            raise AuthenticationError("Your session has ended. Please sign in again.") from error


def new_refresh_token() -> str:
    return secrets.token_urlsafe(32)


_CODE_ALPHABET = "ABCDEFGHJKMNPQRSTVWXYZ23456789"  # no 0/O, 1/I/L or U, which get misread


def new_recovery_code() -> str:
    """About 98 random bits, written in groups so that a person can copy it."""
    return "-".join("".join(secrets.choice(_CODE_ALPHABET) for _ in range(5)) for _ in range(4))


API_KEY_PREFIX = "sk_"


def new_api_key() -> str:
    """Recognisable in a leaked file, and far too random to guess."""
    return API_KEY_PREFIX + secrets.token_urlsafe(32)


def recovery_digest(code: str) -> str:
    """Spaces, dashes and small letters do not matter. Too random to guess, so a fast hash is enough."""
    return token_digest("".join(c for c in code.upper() if c.isalnum()))


def token_digest(token: str) -> str:
    """Refresh tokens are stored hashed: a database leak does not leak sessions."""
    return hashlib.sha256(token.encode()).hexdigest()


_STEP_SECONDS = 30


def new_totp_secret() -> str:
    """160 random bits, in the base32 that authenticator apps read."""
    return base64.b32encode(secrets.token_bytes(20)).decode()


def totp(secret: str, step: int) -> str:
    """RFC 6238: the six digits an authenticator app shows during one 30-second step."""
    digest = hmac.new(base64.b32decode(secret), step.to_bytes(8, "big"), hashlib.sha1).digest()
    start = digest[-1] & 0x0F
    return f"{(int.from_bytes(digest[start : start + 4], 'big') & 0x7FFFFFFF) % 1_000_000:06d}"


def totp_step(secret: str, code: str, after: int) -> int | None:
    """The step a code belongs to: now or a neighbour, since clocks drift, and never one already used."""
    now = int(time.time()) // _STEP_SECONDS
    for step in (now - 1, now, now + 1):
        if step > after and hmac.compare_digest(totp(secret, step).encode(), code.encode()):
            return step
    return None


class SecretBox:
    """Protects stored secrets with a key that is not in the database."""

    def __init__(self, key: str):
        derived = hashlib.sha256(f"second-factor:{key}".encode()).digest()
        self._fernet = Fernet(base64.urlsafe_b64encode(derived))
        self._mac_key = hmac.digest(key.encode(), b"api-keys", "sha256")

    def fingerprint(self, text: str) -> str:
        """A digest for looking a key up: without the server's key a guess cannot even be tested."""
        return hmac.new(self._mac_key, text.encode(), "sha256").hexdigest()

    def seal(self, text: str) -> str:
        return self._fernet.encrypt(text.encode()).decode()

    def open(self, sealed: str) -> str | None:
        """None if it was sealed with another key."""
        try:
            return self._fernet.decrypt(sealed.encode()).decode()
        except InvalidToken:
            return None
