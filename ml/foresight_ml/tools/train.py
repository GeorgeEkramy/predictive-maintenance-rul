"""Train the machine tool models and measure them by cross-validation.

python -m foresight_ml.tools.train --data data/raw/ai4i/ai4i2020.csv
"""

import argparse
import gzip
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
import yaml
from sklearn.metrics import average_precision_score, precision_score, recall_score, roc_auc_score
from sklearn.model_selection import StratifiedKFold

from .. import files
from . import features

ROOT = Path(__file__).resolve().parents[3]
COLUMNS = [
    "id",
    "product",
    "grade",
    "air_k",
    "process_k",
    "speed_rpm",
    "torque_nm",
    "wear_min",
    "failure",
    "TWF",
    "HDF",
    "PWF",
    "OSF",
    "RNF",
]


def load(path: Path) -> pd.DataFrame:
    frame = pd.read_csv(path)
    frame.columns = COLUMNS
    frame["grade"] = frame.grade.map(features.GRADES)
    return frame


def main(data: Path, out: Path, settings: dict) -> dict:
    frame = load(data)
    rows = frame[features.INPUTS].to_numpy("float64")
    x = features.table(rows)
    out.mkdir(parents=True, exist_ok=True)
    metrics, names = {}, []
    targets = {"failure": "failure"} | {name: column for column, name in features.MODES.items()}
    for name, column in targets.items():
        y = frame[column].to_numpy()
        oof = np.zeros(len(y))
        for train, valid in StratifiedKFold(settings["folds"], shuffle=True, random_state=0).split(x, y):
            booster = lgb.train(settings["trees"], lgb.Dataset(x[train], y[train]), settings["rounds"])
            oof[valid] = booster.predict(x[valid])
        flagged = oof >= settings["levels"]["high"]
        metrics[name] = {
            "cases": int(y.sum()),
            "pr_auc": round(float(average_precision_score(y, oof)), 3),
            "roc_auc": round(float(roc_auc_score(y, oof)), 3),
            "recall": round(float(recall_score(y, flagged, zero_division=0)), 3),
            "precision": round(float(precision_score(y, flagged, zero_division=0)), 3),
        }
        final = lgb.train(settings["trees"], lgb.Dataset(x, y), settings["rounds"])
        names.append(f"{name}.txt.gz")
        (out / names[-1]).write_bytes(gzip.compress(final.model_to_string().encode(), mtime=0))
    ranges = {n: [float(frame[n].min()), float(frame[n].max())] for n in features.INPUTS}
    files.seal(out, {"levels": settings["levels"], "ranges": ranges, "metrics": metrics}, names)
    return metrics


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=ROOT / "artifacts" / "tools")
    parser.add_argument("--config", type=Path, default=ROOT / "ml" / "configs" / "tools.yaml")
    a = parser.parse_args()
    print(main(a.data, a.out, yaml.safe_load(a.config.read_text(encoding="utf-8"))))
