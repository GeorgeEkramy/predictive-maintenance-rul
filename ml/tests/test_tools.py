"""The machine tool models on made-up readings."""

import numpy as np
import pandas as pd
import pytest

from foresight_ml.tools import features, predict, train

SETTINGS = {
    "folds": 2,
    "rounds": 60,
    "levels": {"watch": 0.1, "high": 0.5},
    "trees": {"objective": "binary", "learning_rate": 0.2, "min_data_in_leaf": 5, "verbose": -1},
}


@pytest.fixture(scope="module")
def model(tmp_path_factory):
    """Overstrain when wear times torque is large: the only way this machine fails."""
    folder = tmp_path_factory.mktemp("tool")
    rng = np.random.default_rng(0)
    n = 3000
    frame = pd.DataFrame(
        {
            "id": range(n),
            "product": "x",
            "grade": rng.choice(list("LMH"), n),
            "air_k": rng.normal(300, 2, n),
            "process_k": rng.normal(310, 1, n),
            "speed_rpm": rng.uniform(1200, 2800, n),
            "torque_nm": rng.uniform(10, 70, n),
            "wear_min": rng.uniform(0, 250, n),
        }
    )
    broken = (frame.wear_min * frame.torque_nm > 10_000).astype(int)
    for column in ["failure", "OSF"]:
        frame[column] = broken
    for column in ["TWF", "HDF", "PWF", "RNF"]:
        frame[column] = (rng.random(n) < 0.01).astype(int)
    frame[train.COLUMNS].to_csv(folder / "readings.csv", index=False)
    train.main(folder / "readings.csv", folder / "out", SETTINGS)
    return predict.ToolModel(folder / "out")


def reading(**changes):
    values = {"air_k": 300, "process_k": 310, "speed_rpm": 1500, "torque_nm": 40, "wear_min": 20, "grade": 0}
    return values | changes


def test_the_physics_is_computed_from_the_readings():
    row = features.table(np.array([[300, 310, 60, 10, 100, 0]]))[0]

    assert dict(zip(features.FEATURES, row, strict=True))["temp_gap_k"] == 10
    assert row[features.FEATURES.index("power_w")] == pytest.approx(10 * 2 * np.pi)
    assert row[features.FEATURES.index("strain")] == 1000


def test_a_gentle_setting_is_ok_and_needs_no_change(model):
    risk = model.assess(reading())

    assert risk.band == "ok" and not risk.changes


def test_an_overstrained_tool_is_flagged_with_a_way_out(model):
    risk = model.assess(reading(torque_nm=65, wear_min=230))

    assert risk.band == "high" and risk.modes["overstrain"] > 0.5
    changes = dict(risk.changes)
    assert changes["wear_min"] < 230 and changes["torque_nm"] < 65
    assert model.assess(reading(torque_nm=65, wear_min=changes["wear_min"])).band == "ok"
