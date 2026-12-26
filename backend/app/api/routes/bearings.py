"""Is a bearing damaged, from a vibration recording."""

from typing import Annotated, Literal

from fastapi import APIRouter, File, Form, UploadFile
from pydantic import BaseModel

from foresight_ml.bearings import features
from foresight_ml.bearings.predict import BearingModel

from ...core.errors import InvalidInputError
from ...domain.entities import Kind, Severity
from ..deps import MACHINE, Checks, installed, user_limit
from ..schemas import AssetName
from ..uploads import read_signal

router = APIRouter(prefix="/bearings", tags=["bearing"])
Model = Annotated[BearingModel, installed("bearings")]
MAX_SAMPLES = 1_500_000
SURE = 0.8  # above this chance of damage, do not wait


class BearingResult(BaseModel):
    check_id: int
    probability: float  # of damage
    band: Severity
    part: str | None
    knocks: bool  # physics sees impacts repeating, even where the model does not call damage
    shape: dict[str, float]
    marks: dict[str, float]  # each part's fault frequency, Hz
    spectrum_hz: list[float]
    spectrum: list[float]


def geometry(kind: str, balls, ball_mm, pitch_mm, contact_deg) -> features.Bearing:
    if kind != "custom":
        return features.PRESETS[kind]
    if not (balls and ball_mm and pitch_mm) or ball_mm >= pitch_mm:
        raise InvalidInputError(
            "For your own bearing, give the number of balls, their diameter and the larger pitch diameter."
        )
    return features.Bearing(balls, ball_mm, pitch_mm, contact_deg)


@router.post("/check", openapi_extra=MACHINE, dependencies=[user_limit("limit_predict")])
def check(
    model: Model,
    checks: Checks,
    recording: Annotated[UploadFile, File()],
    rate: Annotated[float, Form(ge=12_000, le=200_000)],  # samples per second
    rpm: Annotated[float, Form(ge=60, le=30_000)],
    bearing: Annotated[Literal["6205", "6203", "custom"], Form()] = "6205",
    balls: Annotated[int | None, Form(ge=3, le=60)] = None,
    ball_mm: Annotated[float | None, Form(gt=0, le=500)] = None,
    pitch_mm: Annotated[float | None, Form(gt=0, le=5_000)] = None,
    contact_deg: Annotated[float, Form(ge=0, le=60)] = 0,
    asset: Annotated[AssetName, Form()] = "",
) -> BearingResult:
    shape = geometry(bearing, balls, ball_mm, pitch_mm, contact_deg)
    samples = read_signal(recording, MAX_SAMPLES)
    if len(samples) * features.RATE / rate < features.WINDOW + 8:
        seconds = round((features.WINDOW + 8) / features.RATE + 0.05, 1)
        raise InvalidInputError(
            "The recording is too short: at least {seconds} seconds are needed.", seconds=seconds
        )
    if not samples.std() > 0:
        raise InvalidInputError("The recording never changes. Check the sensor and record again.")
    found = model.assess(samples, rate, rpm, shape)
    if found.probability >= SURE:
        band = Severity.HIGH
    else:
        band = Severity.WATCH if found.probability >= 0.5 or found.knocks else Severity.OK
    facts = {"probability": found.probability, "part": found.part}
    saved = checks.record(Kind.BEARING, asset, band, facts)
    return BearingResult(
        check_id=saved.id,
        probability=found.probability,
        band=band,
        part=found.part,
        knocks=found.knocks,
        shape=found.shape,
        marks=found.marks,
        spectrum_hz=found.spectrum_hz,
        spectrum=found.spectrum,
    )
