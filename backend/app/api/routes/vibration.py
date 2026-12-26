"""Is this vibration level acceptable: the zones of ISO 20816-3, and of ISO 10816-1 for small machines.

A standard's table, not a model. The figures are the ones published for these standards; check them against a
licensed copy before accepting or stopping a machine on them. A level that has climbed well above the
machine's own earlier readings is pointed out even inside a good zone.
"""

from statistics import median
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
# A common rule of thumb: a step of more than a quarter of the B/C boundary is worth looking into.
RISE = 0.25
EARLIER = 10  # readings that say what is usual for this machine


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
    usual: float | None  # set when this reading is well above what the machine used to give


def _usual(checks, asset: str) -> float | None:
    if not asset:
        return None
    history = checks.search(False, None, 0, 100, asset).items  # newest first
    earlier = [c.facts["velocity"] for c in history if c.kind is Kind.VIBRATION][:EARLIER]
    return round(median(earlier), 2) if earlier else None


@router.post("/check", openapi_extra=MACHINE, dependencies=[user_limit("limit_predict")])
def check(body: VibrationReading, checks: Checks) -> VibrationResult:
    limits = LIMITS[body.size, body.support]
    zone = "ABCD"[sum(body.velocity > edge for edge in limits)]  # on an edge counts as the lower zone
    band, facts = BANDS[zone], {"velocity": body.velocity, "zone": zone}
    usual = _usual(checks, body.asset)
    risen = usual is not None and body.velocity - usual > RISE * limits[1]
    if risen:
        facts["usual"] = usual
        band = Severity.WATCH if band is Severity.OK else band
    saved = checks.record(Kind.VIBRATION, body.asset, band, facts)
    return VibrationResult(
        check_id=saved.id, zone=zone, band=band, limits=limits, usual=usual if risen else None
    )
