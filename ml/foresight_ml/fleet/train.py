"""Train on the earlier months, choose alarm levels on the next, measure on the last.

python -m foresight_ml.fleet.train --data folder/with/the/PdM_csv/files
"""

import argparse
import gzip
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
import yaml
from sklearn.metrics import average_precision_score, roc_auc_score

from .. import files
from . import features

ROOT = Path(__file__).resolve().parents[3]
STEP = 3  # hours between the rows learnt from


def read(folder: Path, name: str) -> pd.DataFrame:
    return pd.read_csv(folder / f"PdM_{name}.csv")


def labelled(folder: Path, horizon: int) -> pd.DataFrame:
    table = features.build(*(read(folder, n) for n in ("telemetry", "errors", "maint", "machines")))
    table = table.sort_values("datetime", kind="stable")
    failures = read(folder, "failures")
    failures["datetime"] = pd.to_datetime(failures.datetime).astype("datetime64[ns]")
    for component in features.COMPONENTS:
        broke = failures.loc[failures.failure == component, ["machineID", "datetime"]].sort_values("datetime")
        broke = broke.assign(at=broke.datetime)
        joined = pd.merge_asof(
            table[features.KEYS],
            broke,
            on="datetime",
            by="machineID",
            direction="forward",
            allow_exact_matches=False,
        )
        table[f"fail_{component}"] = (
            (joined["at"] - joined.datetime) <= pd.Timedelta(hours=horizon)
        ).to_numpy()
    return table[table.datetime.dt.hour % STEP == 0].reset_index(drop=True)


def best_level(score: np.ndarray, truth: np.ndarray) -> float:
    levels = np.linspace(0.02, 0.9, 89)
    f1 = [2 * ((score >= c) & truth).sum() / max((score >= c).sum() + truth.sum(), 1) for c in levels]
    return round(float(levels[int(np.argmax(f1))]), 2)


def warned(table: pd.DataFrame, component: str, flagged: np.ndarray) -> tuple[int, int]:
    """Failures for which at least one reading in the hours before raised the alarm."""
    truth = table[f"fail_{component}"].to_numpy()
    events = table.loc[truth, features.KEYS].assign(flag=flagged[truth])
    new = events.groupby("machineID").datetime.diff() != pd.Timedelta(hours=STEP)
    caught = events.groupby(new.cumsum()).flag.any()
    return int(caught.sum()), len(caught)


def main(data: Path, out: Path, settings: dict) -> dict:
    table = labelled(data, settings["horizon_hours"])
    before = table.datetime < pd.Timestamp(settings["valid_from"])
    valid = (table.datetime >= pd.Timestamp(settings["valid_from"])) & (
        table.datetime < pd.Timestamp(settings["test_from"])
    )
    # a day's gap, so that no failure window straddles two parts
    gap = pd.Timedelta(hours=settings["horizon_hours"])
    train = before & (table.datetime < pd.Timestamp(settings["valid_from"]) - gap)
    test = table.datetime >= pd.Timestamp(settings["test_from"]) + gap
    x = table[features.FEATURES].to_numpy()
    out.mkdir(parents=True, exist_ok=True)
    levels, metrics, names = {}, {}, []
    for component in features.COMPONENTS:
        y = table[f"fail_{component}"].to_numpy()
        booster = lgb.train(
            settings["trees"],
            lgb.Dataset(x[train], y[train]),
            settings["max_rounds"],
            valid_sets=[lgb.Dataset(x[valid], y[valid])],
            callbacks=[lgb.early_stopping(100, verbose=False)],
        )
        levels[component] = best_level(booster.predict(x[valid]), y[valid])
        score = booster.predict(x[test])
        flagged = score >= levels[component]
        caught, events = warned(table[test], component, flagged)
        metrics[component] = {
            "pr_auc": round(float(average_precision_score(y[test], score)), 3),
            "roc_auc": round(float(roc_auc_score(y[test], score)), 4),
            "by_chance": round(float(y[test].mean()), 4),
            "precision": round(float((flagged & y[test]).sum() / max(flagged.sum(), 1)), 3),
            "recall": round(float((flagged & y[test]).sum() / max(y[test].sum(), 1)), 3),
            "failures_warned": caught,
            "failures": events,
        }
        names.append(f"{component}.txt.gz")
        text = booster.model_to_string(num_iteration=booster.best_iteration)
        (out / names[-1]).write_bytes(gzip.compress(text.encode(), mtime=0))
    files.seal(out, {"levels": levels, "horizon_hours": settings["horizon_hours"], "metrics": metrics}, names)
    return metrics


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=ROOT / "artifacts" / "fleet")
    parser.add_argument("--config", type=Path, default=ROOT / "ml" / "configs" / "fleet.yaml")
    a = parser.parse_args()
    print(main(a.data, a.out, yaml.safe_load(a.config.read_text(encoding="utf-8"))))
