"""The bearing physics and model on made-up vibration."""

import numpy as np
import pytest
from scipy.io import savemat

from foresight_ml.bearings import data, features, predict, train

RPM = 1750
BEARING = features.PRESETS["6205"]


def vibration(part: str | None, seconds: float = 3, rate: int = 12_000, seed: int = 0) -> np.ndarray:
    """Noise, plus for a damaged part a short ringing knock every time the ball passes the damage."""
    rng = np.random.default_rng(seed)
    t = np.arange(int(seconds * rate)) / rate
    signal = rng.normal(0, 0.1, len(t)) + 0.2 * np.sin(2 * np.pi * RPM / 60 * t)
    if part:
        every = 1 / (BEARING.orders()[part] * RPM / 60)
        since = t % every
        signal += 1.5 * np.exp(-since * 1500) * np.sin(2 * np.pi * 3000 * since)
    return signal


@pytest.fixture(scope="module")
def model(tmp_path_factory):
    folder = tmp_path_factory.mktemp("cwru")
    for number, (label, size, load) in data.FILES.items():
        rate = 48_000 if label == "healthy" else 12_000
        part = None if label == "healthy" else label
        signal = vibration(part, 2, rate, number) * (1 + size / 50 + load / 10)
        savemat(folder / f"{number}.mat", {f"X{number:03d}_DE_time": signal[:, None]})
    metrics = train.main(
        folder,
        folder / "out",
        {"rounds": 80, "trees": {"objective": "multiclass", "learning_rate": 0.2, "verbose": -1}},
    )
    assert all(r["faulty_or_not"] > 0.9 for r in metrics["held_out_fault_size"])
    return predict.BearingModel(folder / "out")


def test_the_fault_frequencies_of_the_6205_match_the_published_ones():
    orders = BEARING.orders()

    assert orders["inner"] == pytest.approx(5.415, abs=0.002)
    assert orders["outer"] == pytest.approx(3.585, abs=0.002)
    assert orders["ball"] == pytest.approx(4.714, abs=0.002)


@pytest.mark.parametrize("part", ["inner", "outer", "ball"])
def test_a_damaged_part_is_found_and_named(model, part):
    result = model.assess(vibration(part, seed=99), 12_000, RPM, BEARING)

    assert result.probability > 0.5 and result.part == part
    assert result.shape["kurtosis"] > 4
    assert len(result.spectrum) == len(result.spectrum_hz) <= predict.CHART_POINTS


def test_a_healthy_bearing_recorded_faster_is_brought_to_the_same_rate(model):
    result = model.assess(vibration(None, rate=48_000, seed=5), 48_000, RPM, BEARING)

    assert result.probability < 0.5 and result.part is None


def test_thinning_keeps_the_peak():
    hz, level = np.arange(5000.0), np.zeros(5000)
    level[1234] = 7

    assert max(predict.thin(hz, level)[1]) == 7


def test_knocks_are_noticed_by_physics_alone():
    def strongest(signal):
        rows = [features.vector(w, RPM, BEARING) for w in features.windows(signal)]
        return max(np.median([r[features.peak_column(p)] for r in rows]) for p in predict.PARTS)

    assert strongest(vibration("outer", seed=3)) >= features.KNOCKS > strongest(vibration(None, seed=3))
