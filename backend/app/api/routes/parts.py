"""How long a kind of part lasts, from the workshop's own record, and which parts in service are due."""

from typing import Annotated

import numpy as np
import pandas as pd
from fastapi import APIRouter, File, Form, UploadFile
from pydantic import BaseModel

from foresight_ml.lifetimes import weibull

from ...core.errors import InvalidInputError
from ...domain.entities import Kind, Severity
from ..deps import MACHINE, Checks, user_limit
from ..schemas import AssetName
from ..uploads import read_table

router = APIRouter(prefix="/parts", tags=["replacement planner"])
MAX_ROWS = 5_000
LISTED = 100  # parts in service returned, most at risk first
RECORDED = 20  # of those in trouble, written to the to-do list
CURVE = 100
WATCH, HIGH = 0.2, 0.5  # chance of failing before the next look
FAILED = {"1", "1.0", "yes", "true", "failed", "y"}
RUNNING = {"0", "0.0", "no", "false", "running", "n"}
Amount = Annotated[float, Form(gt=0, le=1e12, allow_inf_nan=False)]


class InService(BaseModel):
    name: str
    age: float
    chance: float  # of failing within the look-ahead
    band: Severity


class PartsResult(BaseModel):
    failures: int
    running: int
    shape: float
    typical_life: float  # half have failed by this age
    early_life: float  # one in ten has failed by this age
    early_life_low: float  # 8 resamples of the record in 10 put it between these
    early_life_high: float
    pattern: str  # wearout, early or unclear
    replace_at: float | None  # None: replacing on a schedule cannot be shown to save money
    saving: float | None
    in_service: list[InService]  # most at risk first
    ages: list[float]  # for drawing the share still working
    working: list[float]


def _record(upload: UploadFile) -> pd.DataFrame:
    frame = read_table(upload, ("age", "failed"), MAX_ROWS, numbers=("age",))
    if not (np.isfinite(frame.age) & (frame.age > 0) & (frame.age <= 1e12)).all():
        raise InvalidInputError("Every age must be a number above zero.")
    state = frame.failed.astype(str).str.strip().str.lower()
    if not state.isin(FAILED | RUNNING).all():
        raise InvalidInputError("The column failed must say yes or no on every row.")
    frame["failed"] = state.isin(FAILED)
    name = frame["name"] if "name" in frame.columns else pd.Series("", index=frame.index)
    frame["name"] = name.fillna("").astype(str).str.replace(r"[\x00-\x1f<>]", "", regex=True).str[:40]
    return frame


def _band(age: float, chance: float, replace_at: float | None) -> Severity:
    if chance >= HIGH or (replace_at is not None and age >= replace_at):
        return Severity.HIGH
    return Severity.WATCH if chance >= WATCH else Severity.OK


@router.post("/check", openapi_extra=MACHINE, dependencies=[user_limit("limit_predict")])
def check(
    checks: Checks,
    history: Annotated[UploadFile, File()],
    planned_cost: Amount,
    failure_cost: Amount,
    look_ahead: Amount,
    asset: Annotated[AssetName, Form()] = "",
) -> PartsResult:
    frame = _record(history)
    ages, failed = frame.age.to_numpy(float), frame.failed.to_numpy(bool)
    try:
        life = weibull.fit(ages, failed)
    except weibull.NotEnoughToFit as error:
        raise InvalidInputError(
            "Too little to learn from: at least {limit} failures at different ages are needed.",
            limit=weibull.MIN_FAILURES,
        ) from error
    fits = weibull.spread(ages, failed)
    pattern = weibull.pattern(fits)
    # A schedule is only suggested once the record shows wear: otherwise the saving is a guess.
    chosen = weibull.plan(life, planned_cost, failure_cost) if pattern == "wearout" else None
    replace_at = chosen.replace_at if chosen else None

    running = frame[~frame.failed]
    chances = life.chance_within(running.age.to_numpy(float), look_ahead)
    parts = sorted(
        (
            InService(
                name=name or f"#{row + 1}",
                age=float(age),
                chance=round(float(chance), 4),
                band=_band(age, chance, replace_at),
            )
            for row, name, age, chance in zip(
                running.index, running["name"], running.age, chances, strict=True
            )
        ),
        key=lambda p: (p.band is not Severity.HIGH, -p.chance),
    )
    label = f"{asset} " if asset else ""
    troubled = [p for p in parts if p.band is not Severity.OK][:RECORDED]
    for part in troubled:
        facts = {"probability": part.chance}
        if replace_at is not None and part.age >= replace_at:
            facts["due"] = True  # urgent because of its age, whatever the chance says
        checks.record(Kind.PART, f"{label}{part.name}", part.band, facts)
    if not troubled:
        checks.record(Kind.PART, asset, Severity.OK, {"parts": len(parts)})

    early = [f.age_when(0.1) for f in fits] or [life.age_when(0.1)]
    low, high = np.quantile(early, [0.1, 0.9])
    drawn = np.linspace(0, life.age_when(0.99), CURVE)
    return PartsResult(
        failures=int(failed.sum()),
        running=int((~failed).sum()),
        shape=round(life.shape, 3),
        typical_life=round(life.age_when(0.5), 2),
        early_life=round(life.age_when(0.1), 2),
        early_life_low=round(float(low), 2),
        early_life_high=round(float(high), 2),
        pattern=pattern,
        replace_at=None if replace_at is None else round(replace_at, 2),
        saving=None if chosen is None else round(chosen.saving, 4),
        in_service=parts[:LISTED],
        ages=[round(float(a), 2) for a in drawn],
        working=[round(float(s), 4) for s in life.survival(drawn)],
    )
