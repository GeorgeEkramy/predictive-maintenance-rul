"""Will this machine tool setting break something."""

from typing import Annotated, Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field

from foresight_ml.tools.features import GRADES
from foresight_ml.tools.predict import ToolModel

from ...domain.entities import Kind, Severity
from ..deps import MACHINE, Checks, installed, user_limit
from ..schemas import AssetName, Strict

router = APIRouter(prefix="/tools", tags=["machine tool"])
Model = Annotated[ToolModel, installed("tools")]
KELVIN = 273.15


class ToolReading(Strict):
    asset: AssetName = ""
    grade: Literal["L", "M", "H"]  # quality grade of the part being made
    air_c: float = Field(ge=-20, le=80)
    process_c: float = Field(ge=-20, le=150)
    speed_rpm: float = Field(ge=0, le=30_000)
    torque_nm: float = Field(ge=0, le=1_000)
    wear_min: float = Field(ge=0, le=10_000)

    def values(self) -> dict[str, float]:
        """In the model's units."""
        return {
            "air_k": self.air_c + KELVIN,
            "process_k": self.process_c + KELVIN,
            "speed_rpm": self.speed_rpm,
            "torque_nm": self.torque_nm,
            "wear_min": self.wear_min,
            "grade": GRADES[self.grade],
        }


class Change(BaseModel):
    setting: str
    value: float


class ToolResult(BaseModel):
    check_id: int
    probability: float
    band: Severity
    modes: dict[str, float]
    changes: list[Change]
    unfamiliar: list[str]  # inputs outside what the model learnt from: read the answer with care


@router.post("/check", openapi_extra=MACHINE, dependencies=[user_limit("limit_predict")])
def check(body: ToolReading, model: Model, checks: Checks) -> ToolResult:
    values = body.values()
    risk = model.assess(values)
    ranges = model.meta["ranges"]
    unfamiliar = [n for n, v in values.items() if not ranges[n][0] <= v <= ranges[n][1]]
    band = Severity(risk.band)
    saved = checks.record(Kind.TOOL, body.asset, band, {"probability": risk.probability})
    changes = [Change(setting=name, value=value) for name, value in risk.changes]
    return ToolResult(
        check_id=saved.id,
        probability=risk.probability,
        band=band,
        modes=risk.modes,
        changes=changes,
        unfamiliar=unfamiliar,
    )
