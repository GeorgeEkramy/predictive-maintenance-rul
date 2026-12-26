"""Model inputs from one engine's history. Every value uses only cycles up to the one it describes."""

import numpy as np
import pandas as pd

WINDOW = 30  # cycles the networks see
TREND = (10, 30)  # rolling windows the trees see
BREAK_IN = 20  # cycles whose average is what the engine was like when new


def drift(scores: pd.DataFrame) -> np.ndarray:
    """How far each sensor has moved since the engine was new, smoothed over ten cycles."""
    young = scores.expanding().mean().to_numpy().copy()
    young[BREAK_IN:] = young[BREAK_IN - 1 : BREAK_IN]
    return scores.rolling(10, min_periods=1).mean().to_numpy() - young


def table(scores: np.ndarray, cycle: np.ndarray, regime: np.ndarray) -> np.ndarray:
    """One row per cycle for the trees: the reading, its recent level and spread, and its drift."""
    frame = pd.DataFrame(scores)
    parts = [cycle[:, None], regime[:, None], scores]
    for width in TREND:
        rolling = frame.rolling(width, min_periods=1)
        parts += [rolling.mean().to_numpy(), rolling.std().to_numpy()]
    parts.append(drift(frame))
    return np.column_stack(parts).astype("float32")


def channels(scores: np.ndarray, cycle: np.ndarray) -> np.ndarray:
    """One row per cycle for the networks: the reading, its drift and the engine's age."""
    return np.column_stack([scores, drift(pd.DataFrame(scores)), cycle / 200]).astype("float32")


def windows(rows: np.ndarray, last_only: bool = False) -> np.ndarray:
    """The WINDOW rows ending at every row (or only at the last), repeating the first row if too short."""
    padded = np.concatenate([np.repeat(rows[:1], WINDOW - 1, axis=0), rows])
    view = np.lib.stride_tricks.sliding_window_view(padded, WINDOW, axis=0).transpose(0, 2, 1)
    return view[-1:] if last_only else view
