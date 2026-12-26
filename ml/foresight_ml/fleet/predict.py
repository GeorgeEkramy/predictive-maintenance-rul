"""Serving: for each machine, the chance that each component fails in the next 24 hours."""

import gzip
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd

from .. import files
from . import features


@dataclass(frozen=True)
class MachineRisk:
    machine: int
    at: datetime  # the latest reading, which the risks are as of
    risks: dict[str, float]  # component to probability
    alarms: list[str]  # components over their alarm level
    reasons: list[tuple[str, float | None, float]]  # for the riskiest component: feature, value, push


class FleetModel:
    def __init__(self, folder: Path):
        self.meta = files.opened(folder)
        self.boosters = {
            c: lgb.Booster(model_str=gzip.decompress((folder / f"{c}.txt.gz").read_bytes()).decode())
            for c in features.COMPONENTS
        }

    def assess(self, telemetry, errors, maintenance, machines, top: int = 4) -> list[MachineRisk]:
        """Riskiest machine first."""
        table = features.build(telemetry, errors, maintenance, machines)
        latest = table.groupby("machineID", sort=True).tail(1)
        x = latest[features.FEATURES].to_numpy()
        scores = {c: b.predict(x, num_threads=1) for c, b in self.boosters.items()}
        out = []
        for row, (machine, at) in enumerate(zip(latest.machineID, latest.datetime, strict=True)):
            risks = {c: float(scores[c][row]) for c in features.COMPONENTS}
            worst = max(risks, key=risks.get)
            push = self.boosters[worst].predict(x[row : row + 1], pred_contrib=True, num_threads=1)[0][:-1]
            reasons = [
                (features.FEATURES[i], None if np.isnan(x[row, i]) else float(x[row, i]), float(push[i]))
                for i in np.argsort(-push)[:top]
                if push[i] > 0
            ]
            alarms = [c for c, p in risks.items() if p >= self.meta["levels"][c]]
            out.append(MachineRisk(int(machine), pd.Timestamp(at).to_pydatetime(), risks, alarms, reasons))
        return sorted(out, key=lambda m: -max(m.risks.values()))
