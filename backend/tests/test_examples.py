"""The example files the web pages offer give the answers they were made to show."""

from pathlib import Path

import pytest
from conftest import login
from fastapi.testclient import TestClient

from app.main import create_app
from foresight_ml.disks.report import parse

ROOT = Path(__file__).parents[2]
EXAMPLES = ROOT / "frontend/public/examples"


@pytest.fixture
def site(settings):
    shipped = settings.model_copy(update={"artifacts_dir": str(ROOT / "artifacts")})
    with TestClient(create_app(shipped)) as client:
        yield client


def upload(*names):
    return {Path(n).stem: (n, (EXAMPLES / n).read_bytes(), "text/plain") for n in names}


def test_the_bearing_example_has_a_damaged_outer_race(site):
    files = {"recording": upload("bearing.csv")["bearing"]}

    response = site.post(
        "/api/v1/bearings/check",
        files=files,
        data={"rate": "12000", "rpm": "1750"},
        headers=login(site),
    )

    assert response.status_code == 200, response.text
    assert response.json()["band"] != "ok" and response.json()["part"] == "outer"


def test_the_log_example_breaks_in_its_last_third(site):
    response = site.post("/api/v1/logs/check", files=upload("log.csv"), headers=login(site))

    result = response.json()
    assert result["band"] == "high"
    assert result["periods"][0]["start"] > 2000
    assert result["periods"][-1]["channels"][0]["name"] == "temperature"


def test_the_fleet_example_has_machines_in_trouble(site):
    files = upload("telemetry.csv", "errors.csv", "maintenance.csv", "machines.csv")

    response = site.post("/api/v1/fleet/check", files=files, headers=login(site))

    assert response.status_code == 200, response.text
    troubled = {m["machine"] for m in response.json()["machines"] if m["band"] != "ok"}
    assert 2 in troubled and len(troubled) < 4


def test_the_disk_example_reads():
    report = parse((EXAMPLES / "disk.txt").read_text(encoding="utf-8"))

    assert report.capacity_tb == pytest.approx(4.0, abs=0.01) and report.attributes[5] == 328


def test_the_parts_example_suggests_an_age_and_finds_pumps_that_are_due(site):
    costs = {"planned_cost": "200", "failure_cost": "1500", "look_ahead": "500"}
    files = {"history": upload("parts.csv")["parts"]}

    result = site.post("/api/v1/parts/check", files=files, data=costs, headers=login(site)).json()

    assert result["pattern"] == "wearout" and 1000 < result["replace_at"] < 3500
    assert result["in_service"][0]["band"] == "high" and result["in_service"][-1]["band"] == "ok"
