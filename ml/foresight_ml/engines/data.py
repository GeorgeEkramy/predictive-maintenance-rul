"""The C-MAPSS layout, and each sensor put relative to what is normal for its operating condition."""

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

SETTINGS = ["os1", "os2", "os3"]
SENSORS = [f"s{i}" for i in range(1, 22)]
COLUMNS = ["unit", "cycle", *SETTINGS, *SENSORS]
SUBSETS = ("FD001", "FD002", "FD003", "FD004")


def read(path: Path, name: str) -> pd.DataFrame:
    frame = pd.read_csv(path, sep=r"\s+", header=None, names=COLUMNS)
    frame["engine"] = name + "-" + frame.unit.astype(int).astype(str)  # some tools write 1 as 1.0
    frame["subset"] = name
    return frame


def load(folder: Path, clip: int) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, float]]:
    """Runs to failure, runs cut short, and the true remaining life of each cut-short engine."""
    train, test, truth = [], [], {}
    for name in SUBSETS:
        train.append(read(folder / f"train_{name}.txt", name))
        test.append(read(folder / f"test_{name}.txt", name))
        truth |= {f"{name}-{i + 1}": float(v) for i, v in enumerate(np.loadtxt(folder / f"RUL_{name}.txt"))}
    train, test = pd.concat(train, ignore_index=True), pd.concat(test, ignore_index=True)
    # A new engine's wear cannot be seen yet, so very long remaining lives are all taught as `clip`.
    train["rul"] = (train.groupby("engine").cycle.transform("max") - train.cycle).clip(upper=clip)
    return _ordered(train), _ordered(test), truth


def _ordered(frame: pd.DataFrame) -> pd.DataFrame:
    return frame.sort_values(["engine", "cycle"], kind="stable").reset_index(drop=True)


@dataclass(frozen=True)
class Regimes:
    """The operating conditions seen in training and the sensors' usual level and spread in each."""

    centres: np.ndarray  # one row of settings per condition
    mean: np.ndarray  # condition x sensor
    std: np.ndarray
    sensors: list[str]  # those that ever vary

    @classmethod
    def fit(cls, train: pd.DataFrame, count: int = 6) -> "Regimes":
        from sklearn.cluster import KMeans  # training only

        clusters = KMeans(count, n_init=10, random_state=0).fit(train[SETTINGS].to_numpy())
        grouped = train.groupby(clusters.labels_)[SENSORS]
        mean, std = grouped.mean().to_numpy(), grouped.std().to_numpy()
        varies = (std > 1e-6).any(axis=0)
        sensors = [s for s, keep in zip(SENSORS, varies, strict=True) if keep]
        return cls(clusters.cluster_centers_, mean[:, varies], std[:, varies], sensors)

    def apply(self, frame: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
        """The condition of every row, and its sensors as standard scores within that condition."""
        settings = frame[SETTINGS].to_numpy(float)
        regime = ((settings[:, None, :] - self.centres[None]) ** 2).sum(2).argmin(1)
        std = np.where(self.std[regime] > 1e-6, self.std[regime], np.inf)
        scores = (frame[self.sensors].to_numpy(float) - self.mean[regime]) / std
        return regime, scores.astype("float32")

    def to_dict(self) -> dict:
        arrays = {"centres": self.centres, "mean": self.mean, "std": self.std}
        return {k: v.tolist() for k, v in arrays.items()} | {"sensors": self.sensors}

    @classmethod
    def from_dict(cls, values: dict) -> "Regimes":
        return cls(*(np.array(values[k]) for k in ("centres", "mean", "std")), list(values["sensors"]))
