"""How many more cycles each turbofan engine can run."""

from typing import Annotated

import numpy as np
import pandas as pd
from fastapi import APIRouter, File, Form, UploadFile
from pydantic import BaseModel

from foresight_ml.engines.data import COLUMNS
from foresight_ml.engines.predict import EngineModel

from ...core.errors import InvalidInputError
from ...domain.entities import Kind, Severity
from ..deps import MACHINE, Checks, installed, user_limit
from ..schemas import AssetName
from ..uploads import read_columns

router = APIRouter(prefix="/engines", tags=["engine life"])
Model = Annotated[EngineModel, installed("engines")]
MAX_ROWS = 60_000
MAX_ENGINES = 300
SOON, LATER = 30, 80  # cycles left: the ranges whose error bands were measured separately
RECORDED = 20  # the engines closest to failure written to the to-do list
DRAWN, POINTS = 50, 40  # engines closest to failure whose history is drawn, and at how many cycles


class Engine(BaseModel):
    engine: int
    cycles: int  # run so far
    remaining: float  # cycles; at `clip` it means at least that many
    low: float
    high: float
    band: Severity
    unfamiliar: bool  # readings unlike anything the model learnt from: do not trust the number
    at: list[float]  # cycle numbers, for drawing; empty beyond the engines the page lists
    history: list[float]  # the estimate at each of them


class EnginesResult(BaseModel):
    clip: float
    engines: list[Engine]  # least life left first


def _table(upload: UploadFile) -> pd.DataFrame:
    frame = read_columns(upload, COLUMNS, MAX_ROWS)
    counted = frame[["unit", "cycle"]]
    if ((counted % 1 != 0) | (counted < 0) | (counted > 1e9)).any(axis=None):
        raise InvalidInputError("Engine and cycle numbers must be whole numbers.")
    if counted.duplicated().any():
        raise InvalidInputError("An engine has the same cycle number twice.")
    if counted.unit.nunique() > MAX_ENGINES:
        raise InvalidInputError("There are too many engines. The most is {limit}.", limit=MAX_ENGINES)
    return frame.sort_values(["unit", "cycle"], kind="stable")


def _band(remaining: float) -> Severity:
    if remaining <= SOON:
        return Severity.HIGH
    return Severity.WATCH if remaining <= LATER else Severity.OK


def _rank(model: EngineModel, histories: list[tuple[int, pd.DataFrame]]) -> list[Engine]:
    """Every engine with its life left, least first. Only the first ones get a drawn history."""
    frames = [history for _, history in histories]
    latest = model.estimates(frames, [np.array([len(f) - 1]) for f in frames])
    remaining = np.array([float(x[0]) for x in latest])
    order = np.argsort(remaining, kind="stable")
    listed = order[:DRAWN]
    cycles = [np.unique(np.linspace(0, len(frames[i]) - 1, POINTS).round().astype(int)) for i in listed]
    drawn = model.estimates([frames[i] for i in listed], cycles)
    lines = {int(i): (rows, found) for i, rows, found in zip(listed, cycles, drawn, strict=True)}

    engines = []
    for i in order:
        (unit, history), left = histories[i], float(remaining[i])
        rows, found = lines.get(int(i), (np.array([], int), np.array([])))
        low, high = model.interval(left)
        engines.append(
            Engine(
                engine=unit,
                cycles=int(history.cycle.iloc[-1]),
                remaining=round(left, 1),
                low=round(float(low), 1),
                high=round(float(high), 1),
                band=_band(left),
                unfamiliar=model.unfamiliar(history),
                at=history.cycle.to_numpy(float)[rows].tolist(),
                history=[round(float(v), 1) for v in found],
            )
        )
    return engines


@router.post("/check", openapi_extra=MACHINE, dependencies=[user_limit("limit_predict")])
def check(
    model: Model,
    checks: Checks,
    readings: Annotated[UploadFile, File()],
    asset: Annotated[AssetName, Form()] = "",
) -> EnginesResult:
    frame = _table(readings)
    engines = _rank(model, [(int(unit), history) for unit, history in frame.groupby("unit")])
    label = f"{asset} " if asset else ""
    troubled = [e for e in engines if e.band is not Severity.OK][:RECORDED]
    for e in troubled:
        checks.record(Kind.ENGINE, f"{label}#{e.engine}", e.band, {"life": float(np.round(e.remaining))})
    if not troubled:
        checks.record(Kind.ENGINE, asset or "engines", Severity.OK, {"engines": len(engines)})
    return EnginesResult(clip=model.clip, engines=engines)
