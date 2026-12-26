"""Which machines of a fleet are about to lose a component."""

from datetime import datetime
from typing import Annotated

import pandas as pd
from fastapi import APIRouter, File, Form, UploadFile
from pydantic import BaseModel

from foresight_ml.fleet import features
from foresight_ml.fleet.predict import FleetModel, MachineRisk

from ...core.errors import InvalidInputError
from ...domain.entities import Kind, Severity
from ..deps import MACHINE, Checks, installed, user_limit
from ..schemas import AssetName
from ..uploads import read_table

router = APIRouter(prefix="/fleet", tags=["machine fleet"])
Model = Annotated[FleetModel, installed("fleet")]
MAX_ROWS = 100_000
RECORDED = 20  # the riskiest machines written to the to-do list
TELEMETRY = ["datetime", "machineID", *features.SENSORS]
TABLES = {
    "errors": ["datetime", "machineID", "errorID"],
    "maintenance": ["datetime", "machineID", "comp"],
    "machines": ["machineID", "model", "age"],
}


class Reason(BaseModel):
    feature: str
    value: float | None
    push: float


class Machine(BaseModel):
    machine: int
    at: datetime
    band: Severity
    risks: dict[str, float]
    alarms: list[str]
    reasons: list[Reason]


class FleetResult(BaseModel):
    machines: list[Machine]  # riskiest first


def _whole(frame: pd.DataFrame, name: str) -> pd.DataFrame:
    """Machine numbers are whole numbers, the same in every file."""
    numbers = frame.machineID
    if numbers.isna().any() or (numbers % 1 != 0).any() or (numbers.abs() > 1e9).any():
        raise InvalidInputError("The machine numbers in {file} must be whole numbers.", file=name)
    return frame.assign(machineID=numbers.astype("int64"))


def _band(risk: MachineRisk, levels: dict[str, float]) -> Severity:
    if risk.alarms:
        return Severity.HIGH
    close = any(p >= levels[c] / 2 for c, p in risk.risks.items())
    return Severity.WATCH if close else Severity.OK


@router.post("/check", openapi_extra=MACHINE, dependencies=[user_limit("limit_predict")])
def check(
    model: Model,
    checks: Checks,
    telemetry: Annotated[UploadFile, File()],
    errors: Annotated[UploadFile | None, File()] = None,
    maintenance: Annotated[UploadFile | None, File()] = None,
    machines: Annotated[UploadFile | None, File()] = None,
    asset: Annotated[AssetName, Form()] = "",
) -> FleetResult:
    readings = read_table(telemetry, TELEMETRY, MAX_ROWS, ["machineID", *features.SENSORS], ["datetime"])
    tables = [_whole(readings, "telemetry")]
    for name, upload in (("errors", errors), ("maintenance", maintenance), ("machines", machines)):
        columns = TABLES[name]
        if upload is None:
            tables.append(pd.DataFrame(columns=columns))
            continue
        numbers = [c for c in ("machineID", "age") if c in columns]
        times = [c for c in ("datetime",) if c in columns]
        tables.append(_whole(read_table(upload, columns, MAX_ROWS, numbers, times), name))
    ranked = model.assess(*tables)
    levels = model.meta["levels"]
    out = [
        Machine(
            machine=r.machine,
            at=r.at,
            band=_band(r, levels),
            risks=r.risks,
            alarms=r.alarms,
            reasons=[Reason(feature=f, value=v, push=p) for f, v, p in r.reasons],
        )
        for r in ranked
    ]
    label = f"{asset} " if asset else ""
    troubled = [m for m in out if m.band is not Severity.OK][:RECORDED]
    for m in troubled:
        worst = max(m.risks, key=m.risks.get)
        facts = {"component": worst, "probability": m.risks[worst]}
        checks.record(Kind.FLEET, f"{label}#{m.machine}", m.band, facts)
    if not troubled:
        checks.record(Kind.FLEET, asset or "fleet", Severity.OK, {"machines": len(out)})
    return FleetResult(machines=out)
