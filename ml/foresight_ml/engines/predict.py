"""Serving: remaining life of each engine in an uploaded table. Needs NumPy, LightGBM and ONNX Runtime."""

import gzip
from pathlib import Path

import lightgbm as lgb
import numpy as np
import onnxruntime as ort
import pandas as pd

from .. import files
from . import features
from .data import Regimes


class EngineModel:
    def __init__(self, folder: Path):
        self.meta = files.opened(folder)
        self.regimes = Regimes.from_dict(self.meta["regimes"])
        self.clip = self.meta["clip"]
        options = ort.SessionOptions()
        options.intra_op_num_threads = 1  # one request, one core: replicas do the scaling
        self.networks = {
            kind: [ort.InferenceSession(folder / name, options) for name in files]
            for kind, files in self.meta["networks"].items()
        }
        trees = gzip.decompress((folder / "trees.txt.gz").read_bytes()).decode()
        self.trees = lgb.Booster(model_str=trees)

    def trajectory(self, engine: pd.DataFrame) -> np.ndarray:
        """The estimate after each cycle of one engine, using only what was known by then."""
        regime, scores = self.regimes.apply(engine)
        cycle = engine.cycle.to_numpy(float)
        estimates = {"trees": self.trees.predict(features.table(scores, cycle, regime), num_threads=1)}
        stacked = features.windows(features.channels(scores, cycle)).astype("float32")
        for kind, sessions in self.networks.items():
            outputs = [s.run(None, {"x": stacked})[0] for s in sessions]
            estimates[kind] = np.mean(outputs, axis=0) * self.clip
        mixed = sum(weight * estimates[kind] for kind, weight in self.meta["weights"].items())
        return np.clip(mixed, 0, self.clip)

    def unfamiliar(self, engine: pd.DataFrame) -> bool:
        """Whether many readings lie far outside what these sensors did in training."""
        _, scores = self.regimes.apply(engine)
        return bool((np.abs(scores) > 8).mean() > 0.05)

    def interval(self, estimate: float) -> tuple[float, float]:
        """The range that held the truth 8 times in 10 on engines the model had not seen."""
        for band in self.meta["intervals"]:
            if estimate <= band["up_to"]:
                break
        return max(0.0, estimate + band["low"]), estimate + band["high"]
