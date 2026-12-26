"""Train the bearing models and measure them on fault sizes they have not seen.

    python -m foresight_ml.bearings.train --data folder/with/97.mat/and/the/rest

Windows of one recording never sit on both sides of a split, and every test holds out a whole fault size.
"""

import argparse
import gzip
from pathlib import Path

import lightgbm as lgb
import numpy as np
import yaml
from sklearn.metrics import accuracy_score

from .. import files
from . import data as cwru
from . import features
from .predict import damaged_chance

ROOT = Path(__file__).resolve().parents[3]
SIZES = (7, 14, 21)


def table(folder: Path):
    rows, labels, sizes, loads = [], [], [], []
    for number, (label, size, load) in sorted(cwru.FILES.items()):
        signal, rpm = cwru.read(folder, number)
        for window in features.windows(signal):
            rows.append(features.vector(window, rpm, features.PRESETS["6205"]))
            labels.append(cwru.CLASSES.index(label))
            sizes.append(size)
            loads.append(load)
    return np.array(rows), np.array(labels), np.array(sizes), np.array(loads)


def fit(params: dict, rounds: int, x: np.ndarray, y: np.ndarray) -> lgb.Booster:
    """Learning the four conditions apart tells healthy from damaged better than learning only the two."""
    counts = np.bincount(y, minlength=len(cwru.CLASSES))
    weight = len(y) / (len(cwru.CLASSES) * counts[y])  # there are few healthy recordings
    return lgb.train(params | {"num_class": len(cwru.CLASSES)}, lgb.Dataset(x, y, weight=weight), rounds)


def held_out(x, y, size, load, params: dict, rounds: int) -> list[dict]:
    """One result per fault size left out. Healthy recordings have no size: one motor load stands in.

    The model only says healthy or damaged. Which part is damaged is read from the physics, which needs no
    training and did better than a model at it on sizes not seen.
    """
    located = location(x)
    out = []
    for number, left in enumerate(SIZES):
        test = (size == left) | ((size == 0) & (load == number))
        said = damaged_chance(fit(params, rounds, x[~test], y[~test]), x[test]) >= 0.5
        damaged = test & (size == left)
        out.append(
            {
                "fault_size_mils": left,
                "faulty_or_not": round(float(accuracy_score(y[test] > 0, said)), 3),
                "which_part": round(float(accuracy_score(y[damaged], located[damaged])), 3),
            }
        )
    return out


def knock_rule(x, y, size, load) -> dict:
    """How many whole recordings the physics rule alone would flag."""
    columns = [features.peak_column(part) for part in cwru.CLASSES[1:]]
    flagged = {True: [], False: []}  # by damaged or not
    for key in sorted(set(zip(y, size, load, strict=True))):
        recording = (y == key[0]) & (size == key[1]) & (load == key[2])
        strength = np.median(x[recording][:, columns], axis=0).max()
        flagged[bool(key[0])].append(strength >= features.KNOCKS)
    return {
        "damaged_flagged": int(sum(flagged[True])),
        "damaged": len(flagged[True]),
        "healthy_flagged": int(sum(flagged[False])),
        "healthy": len(flagged[False]),
    }


def location(x: np.ndarray) -> np.ndarray:
    """The class of the part whose fault frequency stands out most."""
    columns = [features.peak_column(part) for part in cwru.CLASSES[1:]]
    return x[:, columns].argmax(1) + 1


def main(data: Path, out: Path, settings: dict) -> dict:
    x, y, size, load = table(data)
    params, rounds = settings["trees"], settings["rounds"]
    metrics = {
        "windows": len(y),
        "held_out_fault_size": held_out(x, y, size, load, params, rounds),
        "knock_rule": knock_rule(x, y, size, load),
    }
    out.mkdir(parents=True, exist_ok=True)
    text = fit(params, rounds, x, y).model_to_string()
    (out / "trees.txt.gz").write_bytes(gzip.compress(text.encode(), mtime=0))
    files.seal(out, {"metrics": metrics}, ["trees.txt.gz"])
    return metrics


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=ROOT / "artifacts" / "bearings")
    parser.add_argument("--config", type=Path, default=ROOT / "ml" / "configs" / "bearings.yaml")
    a = parser.parse_args()
    print(main(a.data, a.out, yaml.safe_load(a.config.read_text(encoding="utf-8"))))
