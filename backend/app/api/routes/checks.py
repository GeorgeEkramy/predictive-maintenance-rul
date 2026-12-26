"""The history of checks and the list of what still needs doing."""

from typing import Annotated

from fastapi import APIRouter, Query, Response

from ...domain.entities import Severity
from ..deps import Checks, user_limit
from ..schemas import CheckPage, CheckResponse, CheckUpdate
from ..spreadsheet import csv_download

router = APIRouter(prefix="/checks", tags=["checks"], dependencies=[user_limit("limit_default")])
EXPORT_ROWS = 5000
COLUMNS = ("id", "created_at", "created_by", "kind", "asset", "severity", "facts", "done_at", "note")


@router.get("")
def history(
    checks: Checks,
    open_only: bool = False,
    severity: Severity | None = None,
    offset: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
    asset: Annotated[str | None, Query(min_length=1, max_length=80)] = None,
) -> CheckPage:
    """``asset`` gives one machine's history."""
    page = checks.search(open_only, severity, offset, limit, asset)
    return CheckPage(items=[CheckResponse.model_validate(c) for c in page.items], total=page.total)


@router.get("/summary")
def summary(checks: Checks) -> dict[str, int]:
    """Checks still open, by severity."""
    return checks.tally()


@router.get("/export.csv")
def export(checks: Checks, open_only: bool = False) -> Response:
    rows = checks.search(open_only, None, 0, EXPORT_ROWS).items
    return csv_download("checks.csv", COLUMNS, ([getattr(c, name) for name in COLUMNS] for c in rows))


@router.patch("/{check_id}")
def resolve(check_id: int, body: CheckUpdate, checks: Checks) -> CheckResponse:
    return CheckResponse.model_validate(checks.resolve(check_id, body.done, body.note))


@router.delete("/{check_id}", status_code=204)
def remove(check_id: int, checks: Checks) -> None:
    checks.remove(check_id)
