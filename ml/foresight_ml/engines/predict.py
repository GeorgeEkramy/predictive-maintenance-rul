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

    def estimates(self, engines: list[pd.DataFrame], rows: list[np.ndarray]) -> list[np.ndarray]:
        """Each engine's life left after the cycles at ``rows``, using only what was known by then.

        All engines go through the models in one batch: far quicker than one at a time.
        """
        tables, stacked = [], []
        for engine, wanted in zip(engines, rows, strict=True):
            regime, scores = self.regimes.apply(engine)
            cycle = engine.cycle.to_numpy(float)
            tables.append(features.table(scores, cycle, regime)[wanted])
            stacked.append(features.windows(features.channels(scores, cycle))[wanted])
        x = np.concatenate(stacked).astype("float32")
        weights = self.meta["weights"]
        mixed = weights.get("trees", 0) * self.trees.predict(np.concatenate(tables), num_threads=1)
        for kind, sessions in self.networks.items():
            outputs = [s.run(None, {"x": x})[0] for s in sessions]
            mixed += weights[kind] * np.mean(outputs, axis=0) * self.clip
        return np.split(np.clip(mixed, 0, self.clip), np.cumsum([len(r) for r in rows])[:-1])

    def trajectory(self, engine: pd.DataFrame) -> np.ndarray:
        """The estimate after every cycle of one engine."""
        return self.estimates([engine], [np.arange(len(engine))])[0]

    def unfamiliar(self, engine: pd.DataFrame) -> bool:
        """Whether many readings lie far outside what these sensors did in training."""
        _, scores = self.regimes.apply(engine)
        return bool((np.abs(scores) > 8).mean() > 0.05)

    def interval(self, estimate: float) -> tuple[float, float]:
        """The range that held the truth 8 times in 10 on training engines held out, 73 in 100 on NASA's test set."""
        for band in self.meta["intervals"]:
            if estimate <= band["up_to"]:
                break
        return max(0.0, estimate + band["low"]), estimate + band["high"]
