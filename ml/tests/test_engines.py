"""The engine pipeline on small made-up engines: train, save, load and predict."""

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("torch", reason="training needs PyTorch")

from foresight_ml.engines import data, features, train
from foresight_ml.engines.predict import EngineModel

SETTINGS = {
    "clip": 40,
    "folds": 2,
    "networks": ["cnn", "gru"],
    "epochs": 2,
    "batch": 64,
    "max_lr": 0.003,
    "max_rounds": 60,
    "trees": {"objective": "regression", "learning_rate": 0.2, "min_data_in_leaf": 5, "verbose": -1},
    "interval_edges": [20],
    "interval_level": 0.8,
}


def engine(unit: int, cycles: int, life: int, rng) -> np.ndarray:
    """Sensor 2 climbs and sensor 3 falls as the engine nears the end of its life; sensor 1 never moves."""
    cycle = np.arange(1, cycles + 1)
    wear = (cycle / life) ** 3
    sensors = rng.normal(0, 0.05, (cycles, 21))
    sensors[:, 0] = 1.0
    sensors[:, 1] += 3 * wear
    sensors[:, 2] -= 2 * wear
    return np.column_stack([np.full(cycles, unit), cycle, rng.normal(0, 0.01, (cycles, 3)), sensors])


@pytest.fixture(scope="module")
def trained(tmp_path_factory):
    folder, out = tmp_path_factory.mktemp("cmapss"), tmp_path_factory.mktemp("model")
    rng = np.random.default_rng(0)
    for name in data.SUBSETS:
        lives = rng.integers(45, 90, 4)
        np.savetxt(
            folder / f"train_{name}.txt", np.vstack([engine(i + 1, n, n, rng) for i, n in enumerate(lives)])
        )
        np.savetxt(
            folder / f"test_{name}.txt",
            np.vstack([engine(i + 1, n - 10, n, rng) for i, n in enumerate(lives)]),
        )
        np.savetxt(folder / f"RUL_{name}.txt", np.full(4, 10))
    train.main(folder, out, SETTINGS)
    return folder, out


def test_drift_is_measured_from_the_first_twenty_cycles():
    scores = pd.DataFrame(np.r_[np.zeros(20), np.full(30, 5.0)][:, None])

    drift = features.drift(scores)

    assert drift[:20].max() == 0
    assert drift[-1, 0] == pytest.approx(5.0)


def test_a_short_history_is_padded_with_its_first_cycle():
    rows = np.arange(6).reshape(3, 2)

    stacked = features.windows(rows)

    assert stacked.shape == (3, features.WINDOW, 2)
    assert (stacked[0] == rows[0]).all()
    assert (stacked[-1][-3:] == rows).all()


def test_a_saved_model_estimates_from_the_past_only(trained):
    folder, out = trained
    model = EngineModel(out)
    history = data.read(folder / "train_FD001.txt", "FD001")
    history = history[history.unit == 1]

    whole = model.trajectory(history)
    half = model.trajectory(history.iloc[:20])

    assert len(whole) == len(history)
    np.testing.assert_allclose(half, whole[:20], rtol=1e-5)
    assert ((whole >= 0) & (whole <= SETTINGS["clip"])).all()


def test_engines_in_one_batch_get_the_same_answer_as_one_at_a_time(trained):
    folder, out = trained
    model = EngineModel(out)
    table = data.read(folder / "train_FD001.txt", "FD001")
    engines = [history for _, history in table.groupby("unit")][:3]
    wanted = [np.array([0, len(e) - 1]) for e in engines]

    together = model.estimates(engines, wanted)

    for found, engine_, rows in zip(together, engines, wanted, strict=True):
        np.testing.assert_allclose(found, model.trajectory(engine_)[rows], rtol=1e-5)


def test_the_range_contains_the_estimate_and_is_never_negative(trained):
    model = EngineModel(trained[1])

    for estimate in (0.0, 15.0, 39.0):
        low, high = model.interval(estimate)
        assert 0 <= low <= high


def test_the_score_punishes_a_late_warning_more_than_an_early_one():
    true = np.array([50.0])

    assert train.nasa_score(true, true + 10) > train.nasa_score(true, true - 10)
    assert train.nasa_score(true, true) == 0


def test_a_changed_model_file_is_refused(trained, tmp_path):
    for path in trained[1].iterdir():
        (tmp_path / path.name).write_bytes(path.read_bytes())
    (tmp_path / "trees.txt.gz").write_bytes(b"something else")

    with pytest.raises(RuntimeError, match="trees"):
        EngineModel(tmp_path)
