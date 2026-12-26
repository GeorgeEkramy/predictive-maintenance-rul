"""The engine life check, with a model trained on made-up engines."""

import io
import sys
from pathlib import Path

import numpy as np
import pytest
from conftest import login
from fastapi.testclient import TestClient

from app.main import create_app

pytest.importorskip("torch", reason="training needs PyTorch")
sys.path.insert(0, str(Path(__file__).parents[2] / "ml" / "tests"))
from test_engines import SETTINGS, engine

from foresight_ml.engines import data, train

URL = "/api/v1/engines/check"


@pytest.fixture(scope="module")
def folder(tmp_path_factory):
    cmapss, root = tmp_path_factory.mktemp("cmapss"), tmp_path_factory.mktemp("models")
    rng = np.random.default_rng(0)
    for name in data.SUBSETS:
        lives = rng.integers(45, 90, 4)
        runs = [engine(i + 1, n, n, rng) for i, n in enumerate(lives)]
        np.savetxt(cmapss / f"train_{name}.txt", np.vstack(runs))
        np.savetxt(cmapss / f"test_{name}.txt", np.vstack([run[:-10] for run in runs]))
        np.savetxt(cmapss / f"RUL_{name}.txt", np.full(4, 10))
    train.main(cmapss, root / "engines", SETTINGS)
    return root


@pytest.fixture
def site(settings, folder):
    with TestClient(create_app(settings.model_copy(update={"artifacts_dir": str(folder)}))) as client:
        yield client


def rows() -> np.ndarray:
    """One engine near its end and one still new."""
    rng = np.random.default_rng(1)
    return np.vstack([engine(1, 20, 80, rng), engine(2, 68, 70, rng)])


def as_text(table: np.ndarray, header: bool = False, sep: str = " ") -> str:
    out = io.StringIO()
    heading = sep.join(data.COLUMNS) if header else ""
    np.savetxt(out, table, delimiter=sep, header=heading, comments="")
    return out.getvalue()


def send(site, text):
    return site.post(URL, files={"readings": ("engines.txt", text)}, headers=login(site))


@pytest.mark.parametrize(("header", "sep"), [(False, " "), (True, ",")])
def test_engines_are_ranked_by_the_life_they_have_left(site, header, sep):
    body = send(site, as_text(rows(), header, sep)).json()

    first, second = body["engines"]
    assert (first["engine"], second["engine"]) == (2, 1)
    assert first["low"] <= first["remaining"] <= first["high"] <= body["clip"] + 100
    assert first["cycles"] == 68 and (first["at"][0], first["at"][-1]) == (1, 68)
    assert len(first["at"]) == len(first["history"]) == 40  # enough to draw a line
    assert first["history"][-1] == first["remaining"]
    assert not first["unfamiliar"]


def test_the_engines_near_their_end_reach_the_to_do_list(site):
    who = login(site)
    site.post(URL, files={"readings": ("e.txt", as_text(rows()))}, data={"asset": "Line 3"}, headers=who)

    saved = site.get("/api/v1/checks", headers=who).json()["items"]

    assert any(item["asset"] == "Line 3 #2" and item["kind"] == "engine" for item in saved)


def test_readings_unlike_the_training_engines_are_marked(site):
    odd = rows()
    odd[:, 5:] += 1000

    assert all(e["unfamiliar"] for e in send(site, as_text(odd)).json()["engines"])


@pytest.mark.parametrize(
    ("text", "words"),
    [
        ("1 2 3\n4 5 6\n", "columns in this order"),
        ("unit,cycle\n1,1\n", "missing these columns"),
        (as_text(np.vstack([rows()[:1], rows()[:1]])), "same cycle number twice"),
        ("1 1 " + "0 " * 23 + "oops\n", "not a number"),
        ("", "could not be read"),
    ],
)
def test_a_file_that_cannot_be_used_is_explained(site, text, words):
    response = send(site, text)

    assert response.status_code == 422 and words in response.json()["detail"]
