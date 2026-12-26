"""Record every check, and keep the list of what still needs doing."""

from ..core.errors import NotFoundError
from ..domain.entities import AuditEvent, Check, Kind, Page, Severity
from ..domain.ports import AuditLog, CheckRepository


class CheckService:
    def __init__(self, checks: CheckRepository, audit: AuditLog, actor: str):
        self._checks, self._audit, self._actor = checks, audit, actor

    def record(self, kind: Kind, asset: str, severity: Severity, facts: dict) -> Check:
        return self._checks.add(Check(kind, asset, severity, facts, self._actor))

    def search(
        self, open_only: bool, severity: Severity | None, offset: int, limit: int, asset: str | None = None
    ) -> Page[Check]:
        return self._checks.search(open_only, severity, offset, limit, asset)

    def resolve(self, check_id: int, done: bool, note: str) -> Check:
        if not (check := self._checks.resolve(check_id, done, note)):
            raise NotFoundError("That check could not be found. It may have been removed.")
        self._audit.record(
            AuditEvent(self._actor, "check_done" if done else "check_reopened", f"#{check_id}")
        )
        return check

    def remove(self, check_id: int) -> None:
        if not self._checks.remove(check_id):
            raise NotFoundError("That check could not be found. It may have been removed.")
        self._audit.record(AuditEvent(self._actor, "check_removed", f"#{check_id}"))

    def tally(self) -> dict[str, int]:
        return self._checks.tally()
