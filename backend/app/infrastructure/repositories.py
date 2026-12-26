"""SQL implementations of the repository ports."""

from datetime import UTC, datetime

from sqlalchemy import case, delete, func, select, update
from sqlalchemy.orm import Session

from ..domain.entities import ApiKey, AuditEvent, Check, Kind, Page, Role, SecondFactor, Severity, User
from .db import ApiKeyRow, AuditRow, CheckRow, RecoveryRow, RefreshTokenRow, SecondFactorRow, UserRow


def _user(row: UserRow) -> User:
    return User(row.id, row.username, row.password_hash, Role(row.role), row.active)


class SqlUserRepository:
    def __init__(self, session: Session):
        self._session = session

    def get(self, user_id):
        row = self._session.get(UserRow, user_id)
        return _user(row) if row else None

    def get_by_username(self, username):
        row = self._session.scalar(select(UserRow).where(UserRow.username == username))
        return _user(row) if row else None

    def add(self, username, password_hash, role):
        row = UserRow(username=username, password_hash=password_hash, role=role.value)
        self._session.add(row)
        self._session.commit()
        return _user(row)

    def all(self):
        return [_user(row) for row in self._session.scalars(select(UserRow).order_by(UserRow.id))]

    def taken(self, username):
        query = select(UserRow.id).where(func.lower(UserRow.username) == username.lower())
        return self._session.scalar(query) is not None

    def set_password(self, user_id, password_hash):
        self._session.execute(
            update(UserRow).where(UserRow.id == user_id).values(password_hash=password_hash)
        )
        self._session.commit()

    def set_active(self, user_id, active):
        self._session.execute(update(UserRow).where(UserRow.id == user_id).values(active=active))
        self._session.commit()


class SqlAccountStore:
    def __init__(self, session: Session):
        self._session = session

    def recovery_digest(self, user_id):
        row = self._session.get(RecoveryRow, user_id)
        return row.digest if row else None

    def set_recovery_digest(self, user_id, digest):
        self._session.merge(RecoveryRow(user_id=user_id, digest=digest))
        self._session.commit()

    def erase(self, user):
        for statement in (
            delete(CheckRow).where(CheckRow.created_by == user.username),
            delete(RefreshTokenRow).where(RefreshTokenRow.user_id == user.id),
            delete(RecoveryRow).where(RecoveryRow.user_id == user.id),
            delete(SecondFactorRow).where(SecondFactorRow.user_id == user.id),
            delete(ApiKeyRow).where(ApiKeyRow.user_id == user.id),
            delete(UserRow).where(UserRow.id == user.id),
        ):
            self._session.execute(statement)
        self._session.commit()


class SqlApiKeyStore:
    def __init__(self, session: Session):
        self._session = session

    def add(self, user_id, name, prefix, digest):
        row = ApiKeyRow(user_id=user_id, name=name, prefix=prefix, digest=digest)
        self._session.add(row)
        self._session.commit()
        return _key(row)

    def list(self, user_id):
        rows = select(ApiKeyRow).where(ApiKeyRow.user_id == user_id).order_by(ApiKeyRow.id)
        return [_key(row) for row in self._session.scalars(rows)]

    def find(self, digest):
        row = self._session.scalar(select(ApiKeyRow).where(ApiKeyRow.digest == digest))
        return (_key(row), row.user_id) if row else None

    def touch(self, key_id, at):
        self._session.execute(update(ApiKeyRow).where(ApiKeyRow.id == key_id).values(last_used_at=at))
        self._session.commit()

    def remove(self, user_id, key_id):
        mine = delete(ApiKeyRow).where(ApiKeyRow.id == key_id, ApiKeyRow.user_id == user_id)
        removed = self._session.execute(mine).rowcount == 1
        self._session.commit()
        return removed

    def remove_all(self, user_id):
        self._session.execute(delete(ApiKeyRow).where(ApiKeyRow.user_id == user_id))
        self._session.commit()


def _key(row: ApiKeyRow) -> ApiKey:
    last = row.last_used_at
    return ApiKey(row.id, row.name, row.prefix, _utc(row.created_at), _utc(last) if last else None)


class SqlSecondFactorStore:
    def __init__(self, session: Session):
        self._session = session

    def get(self, user_id):
        row = self._session.get(SecondFactorRow, user_id)
        return SecondFactor(row.sealed_secret, row.confirmed, row.last_step) if row else None

    def put(self, user_id, factor):
        self._session.merge(
            SecondFactorRow(
                user_id=user_id,
                sealed_secret=factor.sealed_secret,
                confirmed=factor.confirmed,
                last_step=factor.last_step,
            )
        )
        self._session.commit()

    def use(self, user_id, step):
        # one statement, so that the same code sent twice at once is accepted only once
        change = update(SecondFactorRow).where(
            SecondFactorRow.user_id == user_id, SecondFactorRow.last_step < step
        )
        used = self._session.execute(change.values(last_step=step, confirmed=True)).rowcount == 1
        self._session.commit()
        return used

    def remove(self, user_id):
        self._session.execute(delete(SecondFactorRow).where(SecondFactorRow.user_id == user_id))
        self._session.commit()


class SqlRefreshTokenStore:
    def __init__(self, session: Session):
        self._session = session

    def add(self, digest, user_id, expires_at):
        self._session.add(RefreshTokenRow(digest=digest, user_id=user_id, expires_at=expires_at))
        self._session.commit()

    def consume(self, digest):
        row = self._session.get(RefreshTokenRow, digest)
        if not row:
            return None, False
        expires = row.expires_at.replace(tzinfo=row.expires_at.tzinfo or UTC)  # SQLite drops it
        if expires < datetime.now(UTC):
            return None, False
        # Conditional update: two concurrent refreshes cannot both win.
        won = self._session.execute(
            update(RefreshTokenRow)
            .where(RefreshTokenRow.digest == digest, RefreshTokenRow.revoked.is_(False))
            .values(revoked=True)
        ).rowcount
        self._session.commit()
        return row.user_id, not won

    def revoke_all(self, user_id):
        self._session.execute(
            update(RefreshTokenRow).where(RefreshTokenRow.user_id == user_id).values(revoked=True)
        )
        self._session.commit()


class SqlAuditLog:
    def __init__(self, session: Session):
        self._session = session

    def record(self, event: AuditEvent):
        self._session.add(
            AuditRow(
                actor=event.actor[:64],
                action=event.action[:64],
                detail=event.detail[:255],
                ip=event.ip[:64],
            )
        )
        self._session.commit()

    def recent(self, limit, actor=None):
        query = select(AuditRow).order_by(AuditRow.id.desc()).limit(limit)
        rows = self._session.scalars(query if actor is None else query.where(AuditRow.actor == actor))
        return [
            AuditEvent(r.actor, r.action, r.detail, r.ip, r.at.replace(tzinfo=r.at.tzinfo or UTC))
            for r in rows
        ]


def _utc(moment: datetime | None) -> datetime | None:
    """SQLite drops the time zone; everything stored is UTC."""
    return moment.replace(tzinfo=moment.tzinfo or UTC).astimezone(UTC) if moment else None


def _check(row: CheckRow) -> Check:
    return Check(
        kind=Kind(row.kind),
        asset=row.asset,
        severity=Severity(row.severity),
        facts=row.facts,
        created_by=row.created_by,
        id=row.id,
        created_at=_utc(row.created_at),
        done_at=_utc(row.done_at),
        note=row.note,
    )


class SqlCheckRepository:
    """With an ``owner``, only that account's checks can be seen or changed."""

    def __init__(self, session: Session, owner: str | None = None):
        self._session, self._owner = session, owner

    def _mine(self, query):
        return query if self._owner is None else query.where(CheckRow.created_by == self._owner)

    def add(self, check):
        row = CheckRow(
            kind=check.kind.value,
            asset=check.asset[:64],
            severity=check.severity.value,
            facts=check.facts,
            created_by=check.created_by,
        )
        self._session.add(row)
        self._session.commit()
        return _check(row)

    def search(self, open_only, severity, offset, limit, asset=None):
        query = self._mine(select(CheckRow))
        if asset is not None:
            query = query.where(CheckRow.asset == asset[:64])  # names are stored cut to this
        if severity:
            query = query.where(CheckRow.severity == severity.value)
        order = [CheckRow.id.desc()]
        if open_only:
            query = query.where(CheckRow.done_at.is_(None), CheckRow.severity != Severity.OK.value)
            order.insert(0, case((CheckRow.severity == Severity.HIGH.value, 0), else_=1))
        total = self._session.scalar(select(func.count()).select_from(query.subquery()))
        rows = self._session.scalars(query.order_by(*order).offset(offset).limit(limit))
        return Page([_check(row) for row in rows], total)

    def _get(self, check_id: int) -> CheckRow | None:
        row = self._session.get(CheckRow, check_id)
        return row if row and self._owner in (None, row.created_by) else None

    def resolve(self, check_id, done, note):
        if not (row := self._get(check_id)):
            return None
        row.done_at, row.note = (datetime.now(UTC) if done else None), note
        self._session.commit()
        return _check(row)

    def remove(self, check_id):
        if not (row := self._get(check_id)):
            return False
        self._session.delete(row)
        self._session.commit()
        return True

    def tally(self):
        query = (
            select(CheckRow.severity, func.count())
            .where(CheckRow.done_at.is_(None))
            .group_by(CheckRow.severity)
        )
        counts = dict.fromkeys((s.value for s in Severity), 0)
        counts.update(dict(self._session.execute(self._mine(query)).all()))
        return counts
