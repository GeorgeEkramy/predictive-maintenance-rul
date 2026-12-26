"""Plain data objects, independent of the web framework and the database."""

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum

DEMO_USERNAME = "demo-visitor"  # the shared account of the optional public demo


class Role(StrEnum):
    ANALYST = "analyst"
    ADMIN = "admin"


class Severity(StrEnum):
    OK = "ok"
    WATCH = "watch"
    HIGH = "high"


class Kind(StrEnum):
    ENGINE = "engine"
    FLEET = "fleet"
    TOOL = "tool"
    DISK = "disk"
    BEARING = "bearing"
    LOG = "log"
    PART = "part"
    VIBRATION = "vibration"


@dataclass(frozen=True)
class User:
    id: int
    username: str
    password_hash: str
    role: Role
    active: bool = True


@dataclass(frozen=True)
class SecondFactor:
    """An authenticator app on an account. In use once a first code has confirmed it."""

    sealed_secret: str
    confirmed: bool = False
    last_step: int = 0  # the 30-second step of the last accepted code, which cannot be used again


@dataclass(frozen=True)
class ApiKey:
    """A key a program uses. Only its first characters are kept in the clear, to tell keys apart."""

    id: int
    name: str
    prefix: str
    created_at: datetime
    last_used_at: datetime | None = None


@dataclass(frozen=True)
class Principal:
    """The authenticated caller, as proven by the access token."""

    id: int
    username: str
    role: Role


@dataclass(frozen=True)
class Check:
    """One look at one machine, and what to do about it."""

    kind: Kind
    asset: str  # what its owner calls the machine
    severity: Severity
    facts: dict  # the few figures worth showing in a list, by name
    created_by: str
    id: int | None = None
    created_at: datetime | None = None
    done_at: datetime | None = None  # when somebody dealt with it
    note: str = ""


@dataclass(frozen=True)
class AuditEvent:
    actor: str
    action: str
    detail: str = ""
    ip: str = ""
    at: datetime | None = None


@dataclass(frozen=True)
class Page[T]:
    items: list[T] = field(default_factory=list)
    total: int = 0
