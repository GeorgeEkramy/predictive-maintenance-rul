"""Measure the detector on a metro train's air compressor, on six recorded failures.

    python -m foresight_ml.anomaly.evaluate --data folder/with/the/MetroPT/csv/files

The files are excerpts around each failure (channels c0 to c14 and a Label column); the first rows of
each, named in the file as "_tr_<rows>_", are healthy.
"""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score

from .detect import detect

ROOT = Path(__file__).resolve().parents[3]
SECONDS_PER_ROW = 10
GAP = 3600 // SECONDS_PER_ROW  # breaks shorter than an hour belong to the same alarm


def warning_hours(alarm: np.ndarray, start: int) -> float | None:
    """Hours between the alarm that led into the failure and its start; negative if it only came afterwards.

    An alarm that had stopped more than an hour before is not counted: it did not warn of this failure.
    """
    on = np.flatnonzero(alarm)
    before = on[on <= start]
    if len(before) and start - before[-1] <= GAP:
        breaks = np.flatnonzero(np.diff(before) > GAP)
        first = before[breaks[-1] + 1] if len(breaks) else before[0]
    elif len(after := on[on > start]):
        first = after[0]
    else:
        return None
    return round(float(start - first) * SECONDS_PER_ROW / 3600, 1)


def evaluate(path: Path) -> dict:
    log = pd.read_csv(path)
    truth = log.pop("Label").to_numpy().astype(bool)
    healthy = int(path.stem.split("_tr_")[1].split("_")[0])
    found = detect(log, healthy)
    score, truth, alarm = found.score[healthy:], truth[healthy:], found.alarm[healthy:]
    start = int(np.argmax(truth))
    return {
        "file": path.stem,
        "pr_auc": round(float(average_precision_score(truth, score)), 3),
        "roc_auc": round(float(roc_auc_score(truth, score)), 3),
        "failure_alarmed": bool(alarm[truth].any()),
        "warning_hours": warning_hours(alarm, start),
        "share_of_time_in_alarm_before_it": round(float(alarm[:start].mean()), 3),
    }


def main(data: Path, out: Path) -> dict:
    rows = [evaluate(p) for p in sorted(data.glob("*.csv"))]
    mean = {
        k: round(float(np.mean([r[k] for r in rows])), 3)
        for k in ("pr_auc", "roc_auc", "share_of_time_in_alarm_before_it")
    }
    metrics = {
        "failures": len(rows),
        "alarmed": sum(r["failure_alarmed"] for r in rows),
        "warned_before_it_began": sum((r["warning_hours"] or 0) > 0 for r in rows),
        "mean": mean,
        "each": rows,
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / "metrics.json").write_text(json.dumps(metrics, indent=1), encoding="utf-8", newline="\n")
    return metrics


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=ROOT / "artifacts" / "anomaly")
    args = parser.parse_args()
    print(json.dumps(main(args.data, args.out), indent=1))
