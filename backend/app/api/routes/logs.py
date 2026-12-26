"""Where did a machine stop behaving like itself, from any table of its readings."""

from typing import Annotated

import numpy as np
import pandas as pd
from fastapi import APIRouter, File, Form, UploadFile
from pydantic import BaseModel

from foresight_ml.anomaly.detect import detect
from foresight_ml.bearings.predict import thin

from ...core.errors import InvalidInputError
from ...domain.entities import Kind, Severity
from ..deps import MACHINE, Checks, user_limit
from ..schemas import AssetName
from ..uploads import read_table

router = APIRouter(prefix="/logs", tags=["machine log"])
MAX_ROWS, MAX_CHANNELS = 200_000, 60
MIN_HEALTHY = 100
TIME_NAMES = ("time", "timestamp", "datetime", "date")
PERIODS_SHOWN = 50


class Channel(BaseModel):
    name: str
    share: float  # of what went wrong in the period


class AlarmPeriod(BaseModel):
    start: int  # row numbers from 0, heading line not counted
    end: int
    start_at: str | None
    end_at: str | None
    channels: list[Channel]


class LogResult(BaseModel):
    check_id: int
    band: Severity
    rows: int
    healthy_rows: int
    channels: list[str]  # the columns read
    ignored: list[str]  # the columns left out, not being numbers
    level: float
    points: list[float]  # row numbers of the score points, thinned for drawing
    score: list[float]
    periods: list[AlarmPeriod]


def split(frame: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series | None, list[str]]:
    """The numeric columns, the time column if there is one, and what is left out."""
    time = next((c for c in frame.columns if c.lower() in TIME_NAMES), None)
    stamps = frame[time].astype(str).str.slice(0, 40) if time else None
    numbers, ignored = {}, []
    for column in (c for c in frame.columns if c != time):
        values = pd.to_numeric(frame[column], errors="coerce")
        if values.notna().mean() >= 0.9:
            numbers[column[:80]] = values.replace([np.inf, -np.inf], np.nan)
        else:
            ignored.append(column[:80])
    return pd.DataFrame(numbers), stamps, ignored


@router.post("/check", openapi_extra=MACHINE, dependencies=[user_limit("limit_predict")])
def check(
    checks: Checks,
    log: Annotated[UploadFile, File()],
    healthy_percent: Annotated[float, Form(ge=5, le=90)] = 30,
    window: Annotated[int, Form(ge=1, le=1_000)] = 60,
    asset: Annotated[AssetName, Form()] = "",
) -> LogResult:
    channels, stamps, ignored = split(read_table(log, (), MAX_ROWS))
    if not 1 <= channels.shape[1] <= MAX_CHANNELS:
        raise InvalidInputError("The log needs between 1 and {limit} columns of numbers.", limit=MAX_CHANNELS)
    healthy = int(len(channels) * healthy_percent / 100)
    if healthy < MIN_HEALTHY:
        raise InvalidInputError(
            "The healthy part is too short. It needs at least {limit} rows.", limit=MIN_HEALTHY
        )
    found = detect(channels, healthy, window)
    band = Severity.OK
    if found.periods:
        band = Severity.HIGH if found.alarm[-1] else Severity.WATCH
    periods = found.periods[-PERIODS_SHOWN:]
    facts = {"periods": len(found.periods), "still_in_alarm": bool(found.alarm[-1])}
    saved = checks.record(Kind.LOG, asset, band, facts)
    points, score = thin(np.arange(len(found.score)), found.score)
    return LogResult(
        check_id=saved.id,
        band=band,
        rows=len(channels),
        healthy_rows=healthy,
        channels=list(channels.columns),
        ignored=ignored,
        level=found.level,
        points=points,
        score=score,
        periods=[
            AlarmPeriod(
                start=p.start,
                end=p.end,
                start_at=None if stamps is None else stamps.iloc[p.start],
                end_at=None if stamps is None else stamps.iloc[p.end],
                channels=[Channel(name=name, share=share) for name, share in p.channels],
            )
            for p in periods
        ],
    )
