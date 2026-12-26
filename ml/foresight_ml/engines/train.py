"""Train the engine models, measure them on the official test sets and save what serving needs.

python -m foresight_ml.engines.train --data path/to/CMaps
"""

import argparse
import gzip
import json
import time
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
import yaml
from sklearn.model_selection import GroupKFold

from .. import files as sealed
from . import features, networks
from .data import SUBSETS, Regimes, load

ROOT = Path(__file__).resolve().parents[3]


def nasa_score(true: np.ndarray, predicted: np.ndarray) -> float:
    """The PHM08 score: a late warning costs more than an early one. Lower is better."""
    d = predicted - true
    return float(np.sum(np.where(d < 0, np.exp(-d / 13) - 1, np.exp(d / 10) - 1)))


def inputs(frame: pd.DataFrame, regimes: Regimes):
    """Tree rows, network windows and engine names, in the frame's order."""
    regime, scores = regimes.apply(frame)
    cycle = frame.cycle.to_numpy(float)
    tables, windows = [], []
    for rows in frame.groupby("engine", sort=False).indices.values():
        tables.append(features.table(scores[rows], cycle[rows], regime[rows]))
        windows.append(features.windows(features.channels(scores[rows], cycle[rows])))
    return np.concatenate(tables), np.concatenate(windows).astype("float32")


def mixture(oof: dict[str, np.ndarray], y: np.ndarray) -> dict[str, float]:
    """Non-negative weights summing to one that fit the out-of-fold estimates best."""
    names = list(oof)
    steps = np.arange(0, 1.0001, 0.05)
    grid = [
        w
        for w in np.array(np.meshgrid(*[steps] * len(names))).T.reshape(-1, len(names))
        if abs(w.sum() - 1) < 1e-9
    ]
    best = min(grid, key=lambda w: np.mean((sum(a * oof[n] for a, n in zip(w, names, strict=True)) - y) ** 2))
    return {n: round(float(w), 2) for n, w in zip(names, best, strict=True)}


def intervals(predicted: np.ndarray, true: np.ndarray, edges: list[float], level: float) -> list[dict]:
    """Conformal bands: how wrong the out-of-fold estimates were, by how much life was estimated."""
    bands, low = [], -np.inf
    for up_to in [*edges, np.inf]:
        errors = (true - predicted)[(predicted > low) & (predicted <= up_to)]
        a, b = np.quantile(errors, [(1 - level) / 2, (1 + level) / 2])
        bands.append({"up_to": float(min(up_to, 1e9)), "low": round(float(a), 1), "high": round(float(b), 1)})
        low = up_to
    return bands


def evaluate(predicted: np.ndarray, truth: np.ndarray, subsets: np.ndarray, clip: int) -> dict:
    """On the last cycle of every official test engine. `rmse` is against the true life, as published."""
    out = {}
    for name in SUBSETS:
        mask = subsets == name
        p, t = predicted[mask], truth[mask]
        out[name] = {
            "engines": int(mask.sum()),
            "rmse": round(float(np.sqrt(np.mean((p - t) ** 2))), 2),
            "score": round(nasa_score(t, p)),
            "rmse_clipped": round(float(np.sqrt(np.mean((p - np.minimum(t, clip)) ** 2))), 2),
        }
    return out


def main(data: Path, out: Path, settings: dict) -> None:
    clip = settings["clip"]
    train, test, truth = load(data, clip)
    regimes = Regimes.fit(train)
    x_trees, x_nets = inputs(train, regimes)
    t_trees, t_nets = inputs(test, regimes)
    last = test.groupby("engine", sort=False).tail(1).index.to_numpy()
    t_trees, t_nets = t_trees[last], t_nets[last]
    engines, subsets = test.engine.to_numpy()[last], test.subset.to_numpy()[last]
    true = np.array([truth[e] for e in engines])
    y = train.rul.to_numpy("float32")
    folds = list(GroupKFold(settings["folds"], shuffle=True, random_state=0).split(y, y, train.engine))
    out.mkdir(parents=True, exist_ok=True)

    oof, tests, files = {}, {}, {}
    rounds = []
    oof["trees"] = np.zeros(len(y))
    for tr, va in folds:
        booster = lgb.train(
            settings["trees"],
            lgb.Dataset(x_trees[tr], y[tr]),
            settings["max_rounds"],
            valid_sets=[lgb.Dataset(x_trees[va], y[va])],
            callbacks=[lgb.early_stopping(100, verbose=False)],
        )
        oof["trees"][va] = booster.predict(x_trees[va])
        rounds.append(booster.best_iteration)
    final = lgb.train(settings["trees"], lgb.Dataset(x_trees, y), int(np.mean(rounds)))
    (out / "trees.txt.gz").write_bytes(gzip.compress(final.model_to_string().encode(), mtime=0))
    tests["trees"] = final.predict(t_trees)
    print(f"trees cv rmse {np.sqrt(np.mean((oof['trees'] - y) ** 2)):.3f} rounds {rounds}", flush=True)

    for kind in settings["networks"]:
        oof[kind], parts, files[kind] = np.zeros(len(y)), [], []
        for number, (tr, va) in enumerate(folds):
            started = time.time()
            model = networks.fit(kind, x_nets, y, tr, number, settings)
            oof[kind][va] = networks.predict(model, x_nets[va], clip)
            parts.append(networks.predict(model, t_nets, clip))
            files[kind].append(f"{kind}-{number}.onnx")
            networks.export(model, x_nets.shape[2], str(out / files[kind][-1]))
            error = np.sqrt(np.mean((oof[kind][va] - y[va]) ** 2))
            print(f"{kind} fold {number} rmse {error:.3f} {time.time() - started:.0f}s", flush=True)
        tests[kind] = np.mean(parts, axis=0)

    weights = mixture(oof, y)
    mixed = np.clip(sum(w * oof[n] for n, w in weights.items()), 0, clip)
    predicted = np.clip(sum(w * tests[n] for n, w in weights.items()), 0, clip)
    bands = intervals(mixed, y, settings["interval_edges"], settings["interval_level"])

    covered = []
    for estimate, t in zip(predicted, np.minimum(true, clip), strict=True):
        band = next(b for b in bands if estimate <= b["up_to"])
        covered.append(estimate + band["low"] - 1e-6 <= t <= estimate + band["high"] + 1e-6)
    metrics = {
        "cv_rmse": {
            n: round(float(np.sqrt(np.mean((np.clip(p, 0, clip) - y) ** 2))), 3) for n, p in oof.items()
        }
        | {"mixture": round(float(np.sqrt(np.mean((mixed - y) ** 2))), 3)},
        "test": {n: evaluate(np.clip(p, 0, clip), true, subsets, clip) for n, p in tests.items()}
        | {"mixture": evaluate(predicted, true, subsets, clip)},
        "interval": {
            "level": settings["interval_level"],
            "covered_on_test": round(float(np.mean(covered)), 3),
        },
    }
    used = {k: v for k, v in files.items() if weights[k]}
    for name in (n for k, v in files.items() if k not in used for n in v):
        (out / name).unlink()  # a network the mixture gives no weight is not shipped
    meta = {
        "clip": clip,
        "regimes": regimes.to_dict(),
        "weights": {n: w for n, w in weights.items() if w},
        "networks": used,
        "intervals": bands,
        "metrics": metrics,
    }
    sealed.seal(out, meta, ["trees.txt.gz", *(n for names in used.values() for n in names)])
    np.savez_compressed(
        out / "evaluation.npz", engines=engines, true=true, **{f"test_{n}": p for n, p in tests.items()}
    )
    print("weights", weights, "\n" + json.dumps(metrics, indent=1))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True, help="folder with train_FD001.txt and the rest")
    parser.add_argument("--out", type=Path, default=ROOT / "artifacts" / "engines")
    parser.add_argument("--config", type=Path, default=ROOT / "ml" / "configs" / "engines.yaml")
    args = parser.parse_args()
    main(args.data, args.out, yaml.safe_load(args.config.read_text(encoding="utf-8")))
