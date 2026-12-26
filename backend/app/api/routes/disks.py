"""Will this hard disk fail soon, from the report its own tools print."""

from typing import Annotated

from fastapi import APIRouter
from pydantic import BaseModel, Field

from foresight_ml.disks.predict import DiskModel
from foresight_ml.disks.report import UnreadableReport, parse

from ...core.errors import InvalidInputError
from ...domain.entities import Kind, Severity
from ..deps import MACHINE, Checks, installed, user_limit
from ..schemas import AssetName, Strict

router = APIRouter(prefix="/disks", tags=["hard disk"])
Model = Annotated[DiskModel, installed("disks")]


class DiskReport(Strict):
    asset: AssetName = ""
    report: str = Field(min_length=20, max_length=100_000)  # as smartctl or CrystalDiskInfo print it


class Reason(BaseModel):
    feature: str
    value: float | None
    push: float  # towards failure when positive


class DiskResult(BaseModel):
    check_id: int
    probability: float  # of failing within 30 days
    usual: float  # the same for any disk picked at random
    band: Severity
    reasons: list[Reason]
    model: str
    capacity_tb: float | None


@router.post("/check", openapi_extra=MACHINE, dependencies=[user_limit("limit_predict")])
def check(body: DiskReport, model: Model, checks: Checks) -> DiskResult:
    try:
        read = parse(body.report)
    except UnreadableReport as error:
        raise InvalidInputError(str(error)) from error
    if read.solid_state:
        raise InvalidInputError(
            "This is a solid-state disk. The check learnt from spinning disks only and cannot judge it."
        )
    risk = model.assess(read.attributes, read.capacity_tb)
    band = Severity(risk.band)
    # only the figures are kept: the report itself holds serial numbers
    facts = {"probability": risk.probability, "model": read.model}
    saved = checks.record(Kind.DISK, body.asset or read.model, band, facts)
    reasons = [Reason(feature=f, value=v, push=p) for f, v, p in risk.reasons]
    return DiskResult(
        check_id=saved.id,
        probability=risk.probability,
        usual=risk.usual,
        band=band,
        reasons=reasons,
        model=read.model,
        capacity_tb=read.capacity_tb,
    )
