"""The bearing check, with a model trained on made-up vibration."""

import sys
from pathlib import Path

import numpy as np
import pytest
from conftest import login
from fastapi.testclient import TestClient
from scipy.io import savemat

from app.main import create_app
from foresight_ml.bearings import data, train

sys.path.insert(0, str(Path(__file__).parents[2] / "ml" / "tests"))
from test_bearings import RPM, vibration

URL = "/api/v1/bearings/check"


@pytest.fixture(scope="module")
def folder(tmp_path_factory):
    root = tmp_path_factory.mktemp("models")
    for number, (label, size, load) in data.FILES.items():
        rate = 48_000 if label == "healthy" else 12_000
        signal = vibration(None if label == "healthy" else label, 2, rate, number) * (
            1 + size / 50 + load / 10
        )
        savemat(root / f"{number}.mat", {f"X{number:03d}_DE_time": signal[:, None]})
    settings = {"rounds": 60, "trees": {"objective": "multiclass", "learning_rate": 0.2, "verbose": -1}}
    train.main(root, root / "bearings", settings)
    return root


@pytest.fixture
def site(settings, folder):
    with TestClient(create_app(settings.model_copy(update={"artifacts_dir": str(folder)}))) as client:
        yield client


def send(site, body: bytes, **form):
    form = {"rate": "12000", "rpm": str(RPM), "asset": "Fan 2"} | form
    return site.post(URL, files={"recording": ("fan.csv", body, "text/csv")}, data=form, headers=login(site))


def text(signal: np.ndarray, with_time: bool = False) -> bytes:
    if with_time:
        rows = [f"{i / 12000:.6f};{v:.6f}" for i, v in enumerate(signal)]
        return ("time;acceleration\n" + "\n".join(rows)).encode()
    return "\n".join(f"{v:.6f}" for v in signal).encode()


def test_a_damaged_outer_race_is_named(site):
    response = send(site, text(vibration("outer", seed=7)))

    assert response.status_code == 200, response.text
    result = response.json()
    assert result["band"] != "ok" and result["part"] == "outer"
    assert result["marks"]["outer"] == pytest.approx(104.56, abs=0.1)
    assert len(result["spectrum"]) == len(result["spectrum_hz"]) > 100


def test_a_time_column_is_recognised_and_a_healthy_bearing_passes(site):
    result = send(site, text(vibration(None, seed=8), with_time=True)).json()

    assert result["band"] == "ok" and result["part"] is None and result["shape"]["rms"] < 0.5


@pytest.mark.parametrize(
    ("body", "form", "words"),
    [
        (b"a\nb\nc\n", {}, "list of numbers"),
        (b"1\n2\n3\n", {}, "too short"),
        (b"5\n" * 20_000, {}, "never changes"),
        (b"1\n2\n", {"rate": "100"}, "Please check"),
        (b"1\n2\n", {"bearing": "custom", "balls": "9"}, "number of balls"),
    ],
)
def test_what_cannot_be_judged_is_explained(site, body, form, words):
    response = send(site, body, **form)

    assert response.status_code == 422 and words in response.json()["detail"], response.text
