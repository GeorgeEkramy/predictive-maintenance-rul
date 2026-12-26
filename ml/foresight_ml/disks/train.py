"""Train on earlier quarters, choose the alarm levels on the next and measure on the one after.

python -m foresight_ml.disks.train --train q4.parquet q1.parquet --valid q2.parquet --test q3.parquet
"""

import argparse
import gzip
import itertools
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
import yaml
from sklearn.metrics import average_precision_score, roc_auc_score

from .. import files
from . import features
from .data import HEALTHY_SHARE, load
from .predict import corrected

ROOT = Path(__file__).resolve().parents[3]


def rule_of_thumb(rows: np.ndarray) -> np.ndarray:
    """The usual advice: worry if any counter of things going wrong is above zero."""
    columns = [features.SMART.index(i) for i in features.ERRORS]
    return (np.nan_to_num(rows[:, columns]) > 0).any(axis=1)


def measure(score, failing, drives: pd.Series, thresholds: dict[str, float], unreadable) -> dict:
    """``unreadable`` rows are at the high level whatever their score, as in serving."""
    out = {
        "rows": len(failing),
        "failing_rows": int(failing.sum()),
        "failed_drives": int(drives[failing].nunique()),
    }
    out["roc_auc"] = round(float(roc_auc_score(failing, score)), 3)
    out["pr_auc_on_sample"] = round(float(average_precision_score(failing, score)), 3)
    for name, level in thresholds.items():
        flagged = (score >= level) | unreadable
        out[name] = {
            "failing_readings_flagged": round(float(flagged[failing].mean()), 3),
            "healthy_readings_flagged": round(float(flagged[~failing].mean()), 4),
            "failed_drives_flagged_in_final_month": round(
                float(pd.Series(flagged[failing]).groupby(drives[failing].to_numpy()).any().mean()), 3
            ),
        }
    return out


def calibration(probability: np.ndarray, failing: np.ndarray) -> list[dict]:
    """Is a shown percentage true? What was said against what happened, over all disks, not the sample."""
    weight = np.where(failing, 1.0, 1 / HEALTHY_SHARE)  # each kept healthy row stands for this many
    out = []
    edges = [0, 0.001, 0.005, 0.02, 0.1, 1.01]
    for low, high in itertools.pairwise(edges):
        band = (probability >= low) & (probability < high)
        if band.any():
            said = np.average(probability[band], weights=weight[band])
            happened = np.average(failing[band], weights=weight[band])
            out.append({"from": low, "said": round(float(said), 5), "happened": round(float(happened), 5)})
    return out


def main(train: list[Path], valid: Path, test: Path, out: Path, settings: dict) -> dict:
    x, y, _ = load(train)
    vx, vy, _ = load([valid])
    tx, ty, drives = load([test])
    params = dict(settings["trees"])
    params["monotone_constraints"] = [
        int(n in {f"smart_{i}" for i in features.ERRORS}) for n in features.FEATURES
    ]
    booster = lgb.train(
        params,
        lgb.Dataset(x, y),
        settings["max_rounds"],
        valid_sets=[lgb.Dataset(vx, vy)],
        callbacks=[lgb.early_stopping(200, verbose=False)],
    )
    healthy = booster.predict(vx)[~vy]
    thresholds = {
        name: float(np.quantile(healthy, 1 - rate)) for name, rate in settings["false_alarms"].items()
    }
    score = booster.predict(tx)
    flagged = rule_of_thumb(tx)
    metrics = {
        "model": measure(score, ty, drives, thresholds, features.losing_data(tx)),
        "unreadable_data_rule": {
            "failing_readings_flagged": round(float(features.losing_data(tx)[ty].mean()), 3),
            "healthy_readings_flagged": round(float(features.losing_data(tx)[~ty].mean()), 4),
        },
        "rule_of_thumb": {
            "failing_readings_flagged": round(float(flagged[ty].mean()), 3),
            "healthy_readings_flagged": round(float(flagged[~ty].mean()), 4),
        },
        # at the rule's own false alarm rate, so that the two can be compared
        "model_at_the_rules_false_alarms": round(
            float((score >= np.quantile(score[~ty], 1 - flagged[~ty].mean()))[ty].mean()), 3
        ),
        "calibration": calibration(corrected(score, HEALTHY_SHARE), ty),
        "rounds": booster.best_iteration,
        "quarters": {"train": [p.stem for p in train], "valid": valid.stem, "test": test.stem},
    }
    failing_rows = int(y.sum())
    usual = failing_rows / (failing_rows + (len(y) - failing_rows) / HEALTHY_SHARE)
    out.mkdir(parents=True, exist_ok=True)
    text = booster.model_to_string(num_iteration=booster.best_iteration)
    (out / "trees.txt.gz").write_bytes(gzip.compress(text.encode(), mtime=0))
    meta = {"healthy_share": HEALTHY_SHARE, "usual": usual, "thresholds": thresholds, "metrics": metrics}
    files.seal(out, meta, ["trees.txt.gz"])
    return metrics


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train", type=Path, nargs="+", required=True)
    parser.add_argument("--valid", type=Path, required=True)
    parser.add_argument("--test", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=ROOT / "artifacts" / "disks")
    parser.add_argument("--config", type=Path, default=ROOT / "ml" / "configs" / "disks.yaml")
    a = parser.parse_args()
    print(main(a.train, a.valid, a.test, a.out, yaml.safe_load(a.config.read_text(encoding="utf-8"))))
