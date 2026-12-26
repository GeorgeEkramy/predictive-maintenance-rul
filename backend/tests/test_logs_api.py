"""The machine log check, which needs no trained model."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[2] / "ml" / "tests"))
from test_anomaly import log

URL = "/api/v1/logs/check"


def send(client, who, frame, **form):
    files = {"log": ("pump.csv", frame.to_csv(index=False).encode(), "text/csv")}
    return client.post(URL, files=files, data=form, headers=who)


def test_the_break_is_dated_and_explained(client, admin):
    frame = log(broken_from=2000)
    frame.insert(0, "Timestamp", [f"t{i}" for i in range(len(frame))])
    frame["operator"] = "Mona"

    response = send(client, admin, frame, healthy_percent="33", asset="Pump 7")

    assert response.status_code == 200, response.text
    result = response.json()
    assert result["band"] == "high" and result["ignored"] == ["operator"]
    assert result["channels"] == ["current", "temperature", "pressure", "switch"]
    last = result["periods"][-1]
    assert last["end_at"] == "t2999" and int(last["start_at"][1:]) >= 2000
    assert last["channels"][0]["name"] == "temperature"
    assert len(result["score"]) == len(result["points"]) <= 600


def test_a_healthy_log_is_left_alone(client, admin):
    assert send(client, admin, log(seed=3), healthy_percent="50").json()["band"] == "ok"


@pytest.mark.parametrize(
    ("frame", "form", "words"),
    [
        (log().head(200), {}, "too short"),
        (log().assign(temperature="x", current="y", pressure="z", switch="w"), {}, "columns of numbers"),
        (log().head(10), {"window": "0"}, "Please check"),
    ],
)
def test_a_log_that_cannot_be_used_is_explained(client, admin, frame, form, words):
    response = send(client, admin, frame, **form)

    assert response.status_code == 422 and words in response.json()["detail"], response.text
