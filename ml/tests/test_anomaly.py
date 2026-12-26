"""The detector on made-up machine logs."""

import numpy as np
import pandas as pd

from foresight_ml.anomaly.detect import detect


def log(rows: int = 3000, broken_from: int | None = None, seed: int = 0) -> pd.DataFrame:
    """Current and temperature follow the load; after `broken_from` the temperature runs away from it."""
    rng = np.random.default_rng(seed)
    load = 50 + 20 * np.sin(np.arange(rows) / 40) + rng.normal(0, 1, rows)
    frame = pd.DataFrame(
        {
            "current": load * 0.2 + rng.normal(0, 0.2, rows),
            "temperature": 30 + load * 0.5 + rng.normal(0, 0.5, rows),
            "pressure": 8 + rng.normal(0, 0.1, rows),
            "switch": np.ones(rows),  # never moves
        }
    )
    if broken_from is not None:
        frame.loc[broken_from:, "temperature"] += np.linspace(0, 40, rows - broken_from)
    return frame


def test_the_break_is_found_and_the_guilty_channel_named():
    found = detect(log(broken_from=2000), healthy_rows=1000)

    assert not found.alarm[:2000].any()
    assert found.alarm[-500:].all()
    last = found.periods[-1]
    assert last.end == 2999 and last.channels[0][0] == "temperature"


def test_a_healthy_machine_is_left_alone():
    found = detect(log(seed=3), healthy_rows=1500)

    assert found.alarm.mean() < 0.02


def test_only_past_readings_are_used():
    whole = detect(log(broken_from=2000), healthy_rows=1000)
    cut = detect(log(broken_from=2000).iloc[:2500], healthy_rows=1000)

    np.testing.assert_allclose(cut.score, whole.score[:2500])


def test_missing_readings_do_not_break_it():
    frame = log()
    frame.loc[100:120, "pressure"] = np.nan

    assert np.isfinite(detect(frame, healthy_rows=1000).score).all()
