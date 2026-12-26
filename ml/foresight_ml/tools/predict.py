"""Serving: the risk of this setting, which kind of failure, and the smallest change that would help."""

import gzip
from dataclasses import dataclass
from pathlib import Path

import lightgbm as lgb
import numpy as np

from .. import files
from . import features

ADJUSTABLE = ["speed_rpm", "torque_nm", "wear_min"]  # what an operator can change: the last by a new tool


@dataclass(frozen=True)
class ToolRisk:
    probability: float
    band: str  # ok, watch or high
    modes: dict[str, float]  # heat, power, overstrain
    changes: list[tuple[str, float]]  # one setting and the value nearest to today's that brings risk to "ok"


class ToolModel:
    def __init__(self, folder: Path):
        self.meta = files.opened(folder)
        self.boosters = {
            name: lgb.Booster(model_str=gzip.decompress((folder / f"{name}.txt.gz").read_bytes()).decode())
            for name in ("failure", *features.MODES.values())
        }

    def _predict(self, name: str, rows: np.ndarray) -> np.ndarray:
        return self.boosters[name].predict(features.table(rows), num_threads=1)

    def assess(self, values: dict[str, float]) -> ToolRisk:
        row = np.array([[values[name] for name in features.INPUTS]], "float64")
        probability = float(self._predict("failure", row)[0])
        levels = self.meta["levels"]
        band = (
            "high" if probability >= levels["high"] else "watch" if probability >= levels["watch"] else "ok"
        )
        modes = {name: float(self._predict(name, row)[0]) for name in features.MODES.values()}
        return ToolRisk(probability, band, modes, self._changes(row) if band != "ok" else [])

    def _changes(self, row: np.ndarray) -> list[tuple[str, float]]:
        found = []
        for name in ADJUSTABLE:
            column = features.INPUTS.index(name)
            low, high = self.meta["ranges"][name]
            # a worn tool can only be replaced by a fresher one
            values = np.linspace(low, min(high, row[0, column]) if name == "wear_min" else high, 201)
            rows = np.repeat(row, len(values), axis=0)
            rows[:, column] = values
            safe = values[self._predict("failure", rows) < self.meta["levels"]["watch"]]
            if len(safe):
                found.append((name, float(safe[np.abs(safe - row[0, column]).argmin()])))
        return found
