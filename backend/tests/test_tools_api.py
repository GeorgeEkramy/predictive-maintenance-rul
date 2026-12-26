"""The machine tool check, with the shipped model."""

from pathlib import Path

import pytest
from conftest import login
from fastapi.testclient import TestClient

from app.main import create_app

ARTIFACTS = Path(__file__).parents[2] / "artifacts"
URL = "/api/v1/tools/check"


@pytest.fixture
def shipped(settings):
    with TestClient(create_app(settings.model_copy(update={"artifacts_dir": str(ARTIFACTS)}))) as client:
        yield client


def reading(**changes):
    gentle = {"asset": "Mill 3", "grade": "L", "air_c": 25, "process_c": 35}
    return gentle | {"speed_rpm": 1500, "torque_nm": 40, "wear_min": 20} | changes


def test_a_gentle_setting_is_ok_and_is_recorded(shipped):
    who = login(shipped)

    result = shipped.post(URL, json=reading(), headers=who).json()

    assert result["band"] == "ok" and result["probability"] < 0.1 and not result["unfamiliar"]
    [saved] = shipped.get("/api/v1/checks", headers=who).json()["items"]
    assert (saved["id"], saved["kind"], saved["asset"]) == (result["check_id"], "tool", "Mill 3")


def test_an_overstrained_tool_is_flagged_with_changes_that_would_help(shipped):
    strained = reading(speed_rpm=1400, torque_nm=55, wear_min=230)  # within the power limit
    result = shipped.post(URL, json=strained, headers=login(shipped)).json()

    assert result["band"] == "high" and result["modes"]["overstrain"] > 0.5
    assert {c["setting"] for c in result["changes"]} >= {"wear_min"}


def test_values_the_model_never_saw_are_pointed_out(shipped):
    result = shipped.post(URL, json=reading(speed_rpm=20_000), headers=login(shipped)).json()

    assert result["unfamiliar"] == ["speed_rpm"]


def test_bad_values_are_refused_in_words(shipped):
    response = shipped.post(URL, json=reading(torque_nm=-1, asset="<script>"), headers=login(shipped))

    assert response.status_code == 422
    assert {e["values"]["field"] for e in response.json()["errors"]} == {"Torque", "Machine name"}


def test_a_key_may_run_the_check(shipped):
    who = login(shipped)
    body = {"name": "line sensor", "password": "correct-horse-battery-staple"}
    key = shipped.post("/api/v1/auth/keys", json=body, headers=who).json()["key"]

    response = shipped.post(URL, json=reading(), headers={"Authorization": f"Bearer {key}"})

    assert response.status_code == 200


def test_a_server_without_the_model_says_so(client, admin):
    response = client.post(URL, json=reading(), headers=admin)

    assert response.status_code == 503 and "not installed" in response.json()["detail"]
