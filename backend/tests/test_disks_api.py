"""The hard disk check, with a model trained on made-up drives."""

import sys
from pathlib import Path

import pytest
from conftest import login
from fastapi.testclient import TestClient

from app.main import create_app

sys.path.insert(0, str(Path(__file__).parents[2] / "ml" / "tests"))
from test_disks import SMARTCTL, quarter

URL = "/api/v1/disks/check"


@pytest.fixture(scope="module")
def folder(tmp_path_factory):
    pytest.importorskip("pyarrow")
    from foresight_ml.disks import train

    root = tmp_path_factory.mktemp("models")
    files = [quarter(root / f"q{i}.parquet", i) for i in range(3)]
    trees = {"objective": "binary", "metric": "auc", "learning_rate": 0.1, "verbose": -1}
    settings = {"max_rounds": 60, "trees": trees, "false_alarms": {"watch": 0.05, "high": 0.005}}
    train.main(files[:1], files[1], files[2], root / "disks", settings)
    return root


@pytest.fixture
def site(settings, folder):
    with TestClient(create_app(settings.model_copy(update={"artifacts_dir": str(folder)}))) as client:
        yield client


def test_a_report_is_judged_and_only_its_figures_are_kept(site):
    who = login(site)

    result = site.post(URL, json={"report": SMARTCTL}, headers=who).json()

    assert result["band"] == "high" and result["probability"] > result["usual"]
    assert result["model"] == "ST4000DM004-2CV104" and result["reasons"][0]["feature"] == "smart_5"
    [saved] = site.get("/api/v1/checks", headers=who).json()["items"]
    assert saved["asset"] == "ST4000DM004-2CV104" and "XXXXXXXX" not in str(saved)


@pytest.mark.parametrize(
    ("report", "words"),
    [
        ("this is not a disk report at all", "smartctl"),
        ("Rotation Rate: Solid State Device\n" + "x" * 40, "solid-state"),
        ("x" * 100_001, "Please check"),
    ],
)
def test_what_cannot_be_judged_is_explained(site, report, words):
    response = site.post(URL, json={"report": report}, headers=login(site))

    assert response.status_code == 422 and words in response.json()["detail"]
