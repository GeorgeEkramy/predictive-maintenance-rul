"""Learn how a machine's readings move together while it is healthy, and flag where that stops being true.

No failure is needed to train it, so it works on anybody's log. The first rows must be from a healthy time.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd

KEPT_VARIANCE = 0.95  # of the healthy readings, how much the learnt relationships must explain
LEVEL = 0.995  # the alarm level is this quantile of the healthy scores
HOLD, SHARE = 30, 0.8  # an alarm needs this share of the last HOLD readings over the level
CLIP = 10.0


@dataclass(frozen=True)
class Period:
    start: int  # row numbers, both included
    end: int
    channels: list[tuple[str, float]]  # those that moved most, with their share of the deviation


@dataclass(frozen=True)
class Anomalies:
    score: np.ndarray  # one per row
    level: float
    alarm: np.ndarray  # bool, one per row
    periods: list[Period]


def smoothed(values: np.ndarray, window: int) -> np.ndarray:
    """Level and spread of each channel over the last `window` readings: past values only."""
    rolling = pd.DataFrame(values).ffill().rolling(window, min_periods=1)
    return np.nan_to_num(np.column_stack([rolling.mean().to_numpy(), rolling.std().to_numpy()]))


def detect(log: pd.DataFrame, healthy_rows: int, window: int = 60, top: int = 3) -> Anomalies:
    """`log` holds only numeric channels, one row per reading, oldest first."""
    x = smoothed(log.to_numpy("float64"), window)
    mean, std = x[:healthy_rows].mean(0), x[:healthy_rows].std(0)
    x = np.clip((x - mean) / np.where(std > 1e-6, std, 1.0), -CLIP, CLIP)
    _, sizes, components = np.linalg.svd(x[:healthy_rows], full_matrices=False)
    explained = np.cumsum(sizes**2) / max(np.sum(sizes**2), 1e-12)
    keep = components[: int(np.searchsorted(explained, KEPT_VARIANCE)) + 1]
    unexplained = (x - x @ keep.T @ keep) ** 2
    score = unexplained.mean(1)
    level = float(np.quantile(score[:healthy_rows], LEVEL))
    over = pd.Series(score > level).rolling(HOLD, min_periods=HOLD).mean().to_numpy()
    alarm = np.nan_to_num(over) >= SHARE
    # A broken relationship implicates every channel in it: the one that also left its own usual range is the
    # likelier culprit, so weigh each by how far it moved.
    blame = unexplained * (1 + np.abs(x))
    channels = blame[:, : log.shape[1]] + blame[:, log.shape[1] :]  # level and spread together
    return Anomalies(score, level, alarm, _periods(alarm, channels, list(log.columns), top))


def _periods(alarm: np.ndarray, deviation: np.ndarray, names: list[str], top: int) -> list[Period]:
    edges = np.flatnonzero(np.diff(np.r_[0, alarm.astype(int), 0]))
    out = []
    for start, stop in zip(edges[::2], edges[1::2], strict=True):
        share = deviation[start:stop].sum(0)
        share = share / max(share.sum(), 1e-12)
        order = np.argsort(-share)[:top]
        out.append(Period(int(start), int(stop - 1), [(names[i], round(float(share[i]), 3)) for i in order]))
    return out
