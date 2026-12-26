"""Is this vibration level acceptable: the zones of ISO 20816-3, and of ISO 10816-1 for small machines.

A standard's table, not a model. The figures are the ones published for these standards; check them against a
licensed copy before accepting or stopping a machine on them.
"""

from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field

from ...domain.entities import Kind, Severity
from ..deps import MACHINE, Checks, user_limit
from ..schemas import AssetName, Strict

router = APIRouter(prefix="/vibration", tags=["vibration level"])

SMALL = (0.71, 1.8, 4.5)  # up to 15 kW, however it is mounted
# Upper edge of zones A, B and C, in mm/s r.m.s.
LIMITS = {
    ("small", "rigid"): SMALL,
    ("small", "flexible"): SMALL,
    ("medium", "rigid"): (1.4, 2.8, 4.5),  # 15 to 300 kW
    ("medium", "flexible"): (2.3, 4.5, 7.1),
    ("large", "rigid"): (2.3, 4.5, 7.1),  # over 300 kW
    ("large", "flexible"): (3.5, 7.1, 11.0),
}
BANDS = {"A": Severity.OK, "B": Severity.OK, "C": Severity.WATCH, "D": Severity.HIGH}


class VibrationReading(Strict):
    asset: AssetName = ""
    velocity: float = Field(ge=0, le=1_000, allow_inf_nan=False)  # mm/s r.m.s., 10 to 1000 Hz
    size: Literal["small", "medium", "large"]
    support: Literal["rigid", "flexible"]


class VibrationResult(BaseModel):
    check_id: int
    zone: Literal["A", "B", "C", "D"]
    band: Severity
    limits: tuple[float, float, float]


@router.post("/check", openapi_extra=MACHINE, dependencies=[user_limit("limit_predict")])
def check(body: VibrationReading, checks: Checks) -> VibrationResult:
    limits = LIMITS[body.size, body.support]
    zone = "ABCD"[sum(body.velocity > edge for edge in limits)]  # on an edge counts as the lower zone
    saved = checks.record(Kind.VIBRATION, body.asset, BANDS[zone], {"velocity": body.velocity, "zone": zone})
    return VibrationResult(check_id=saved.id, zone=zone, band=BANDS[zone], limits=limits)
