"""The fleet check, with the shipped model and a made-up fleet."""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from conftest import login
from fastapi.testclient import TestClient

from app.main import create_app

ARTIFACTS = Path(__file__).parents[2] / "artifacts"
URL = "/api/v1/fleet/check"


@pytest.fixture
def shipped(settings):
    with TestClient(create_app(settings.model_copy(update={"artifacts_dir": str(ARTIFACTS)}))) as client:
        yield client


def telemetry(hours: int = 96, **shifts) -> bytes:
    """Two steady machines; machine 2's last day is shifted by ``shifts``."""
    rng = np.random.default_rng(0)
    frames = []
    for machine in (1, 2):
        frame = pd.DataFrame(
            {
                "datetime": pd.date_range("2015-11-01", periods=hours, freq="h"),
                "machineID": machine,
                "volt": rng.normal(170, 10, hours),
                "rotate": rng.normal(447, 30, hours),
                "pressure": rng.normal(100, 8, hours),
                "vibration": rng.normal(40, 3, hours),
            }
        )
        if machine == 2:
            for sensor, shift in shifts.items():
                frame.loc[hours - 24 :, sensor] += shift
        frames.append(frame)
    return pd.concat(frames).to_csv(index=False).encode()


def send(site, who, **files):
    parts = {name: (f"{name}.csv", body, "text/csv") for name, body in files.items()}
    return site.post(URL, files=parts, data={"asset": "Line A"}, headers=who)


def test_the_machine_in_trouble_comes_first(shipped):
    who = login(shipped)
    errors = b"datetime,machineID,errorID\n2015-11-04 10:00:00,2,error5\n"

    response = send(shipped, who, telemetry=telemetry(vibration=25, rotate=-20), errors=errors)

    assert response.status_code == 200, response.text
    first = response.json()["machines"][0]
    assert first["machine"] == 2 and first["band"] != "ok"
    assert max(first["risks"], key=first["risks"].get) == "comp4"
    saved = shipped.get("/api/v1/checks", headers=who).json()["items"]
    assert [c["asset"] for c in saved] == ["Line A #2"]


@pytest.mark.parametrize(
    ("files", "words"),
    [
        ({"telemetry": b"a,b\n1,2\n"}, "missing these columns"),
        ({"telemetry": b"\x00\xff\xfe not a table"}, "telemetry.csv"),
        ({"telemetry": b"datetime,machineID,volt,rotate,pressure,vibration\n"}, "has no rows"),
        (
            {"telemetry": b"datetime,machineID,volt,rotate,pressure,vibration\nnoon,1,1,1,1,1\n"},
            "date and time",
        ),
        (
            {"telemetry": b"datetime,machineID,volt,rotate,pressure,vibration\n2015-01-01,1.5,1,1,1,1\n"},
            "whole",
        ),
        ({"telemetry": telemetry(48), "errors": b"nothing,useful\n1,2\n"}, "errors.csv"),
    ],
)
def test_a_file_that_cannot_be_used_is_explained(shipped, files, words):
    response = send(shipped, login(shipped), **files)

    assert response.status_code == 422 and words in response.json()["detail"], response.text
