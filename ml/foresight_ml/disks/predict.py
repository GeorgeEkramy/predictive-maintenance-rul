"""Serving: the chance that one disk fails within 30 days, and what speaks for and against."""

import gzip
from dataclasses import dataclass
from pathlib import Path

import lightgbm as lgb
import numpy as np

from .. import files
from . import features


def corrected(probability: float, healthy_share: float) -> float:
    """A probability learnt where healthy rows were kept far less often than failing ones."""
    weighted = probability * healthy_share
    return weighted / (weighted + 1 - probability)


@dataclass(frozen=True)
class DiskRisk:
    probability: float  # of failing within 30 days
    usual: float  # the same for any disk picked at random
    band: str  # ok, watch or high
    reasons: list[tuple[str, float | None, float]]  # feature, its value, push towards failure


class DiskModel:
    def __init__(self, folder: Path):
        self.meta = files.opened(folder)
        trees = gzip.decompress((folder / "trees.txt.gz").read_bytes()).decode()
        self.trees = lgb.Booster(model_str=trees)

    def assess(self, attributes: dict[int, float], capacity_tb: float | None, top: int = 5) -> DiskRisk:
        row = features.row(attributes, capacity_tb)
        score = float(self.trees.predict(row, num_threads=1)[0])
        push = self.trees.predict(row, pred_contrib=True, num_threads=1)[0][:-1]
        order = np.argsort(-np.abs(push))[:top]
        reasons = [
            (features.FEATURES[i], None if np.isnan(row[0, i]) else float(row[0, i]), float(push[i]))
            for i in order
        ]
        thresholds = self.meta["thresholds"]
        # unreadable data means act now, whatever the model thinks of the rest
        act = score >= thresholds["high"] or features.losing_data(row)[0]
        band = "high" if act else "watch" if score >= thresholds["watch"] else "ok"
        share = self.meta["healthy_share"]
        return DiskRisk(corrected(score, share), self.meta["usual"], band, reasons)
