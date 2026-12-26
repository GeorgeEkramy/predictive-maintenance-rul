"""Serving: healthy or damaged, which part the physics points to, and the picture behind it."""

import gzip
from dataclasses import dataclass
from pathlib import Path

import lightgbm as lgb
import numpy as np

from .. import files
from . import features

PARTS = ["inner", "ball", "outer"]
CHART_POINTS = 600


def damaged_chance(model: lgb.Booster, x: np.ndarray) -> np.ndarray:
    """The model knows healthy (its first class) and three kinds of damage: the chance of any of them."""
    return 1 - model.predict(x, num_threads=1)[:, 0]


@dataclass(frozen=True)
class BearingResult:
    probability: float  # of damage
    part: str | None  # only when damaged or knocking
    knocks: bool  # impacts repeat at a fault rate, whatever the model says
    shape: dict[str, float]  # rms, peak, crest, kurtosis and so on
    marks: dict[str, float]  # each part's fault frequency in Hz
    spectrum_hz: list[float]  # envelope spectrum, thinned for drawing
    spectrum: list[float]


class BearingModel:
    def __init__(self, folder: Path):
        files.opened(folder)
        trees = gzip.decompress((folder / "trees.txt.gz").read_bytes()).decode()
        self.trees = lgb.Booster(model_str=trees)

    def assess(
        self, samples: np.ndarray, rate: float, rpm: float, bearing: features.Bearing
    ) -> BearingResult:
        """`samples` are accelerations at `rate` per second, at least one window of them once resampled."""
        signal = features.resample(samples, rate)
        rows = np.array([features.vector(w, rpm, bearing) for w in features.windows(signal)])
        probability = float(np.median(damaged_chance(self.trees, rows)))
        strength = [float(np.median(rows[:, features.peak_column(p)])) for p in PARTS]
        knocks = max(strength) >= features.KNOCKS
        part = PARTS[int(np.argmax(strength))] if probability >= 0.5 or knocks else None
        marks = {p: order * rpm / 60 for p, order in bearing.orders().items() if p in PARTS}
        hz, level = features.envelope_spectrum(signal)
        keep = hz <= max(marks.values()) * 3.5  # three harmonics of the fastest fault
        hz, level = thin(hz[keep], level[keep])
        return BearingResult(probability, part, knocks, features.shape(signal), marks, hz, level)


def thin(hz: np.ndarray, level: np.ndarray) -> tuple[list[float], list[float]]:
    """At most CHART_POINTS points, keeping the highest of each stretch so that no peak disappears."""
    step = max(1, len(hz) // CHART_POINTS + (len(hz) % CHART_POINTS > 0))
    picks = [i + int(np.argmax(level[i : i + step])) for i in range(0, len(hz), step)]
    return [round(float(hz[i]), 2) for i in picks], [float(f"{level[i]:.4g}") for i in picks]
