"""The vibration zones, at and around their edges."""

import pytest
from conftest import login

URL = "/api/v1/vibration/check"
READING = {"asset": "Fan 2", "velocity": 2.0, "size": "medium", "support": "rigid"}


@pytest.mark.parametrize(
    ("velocity", "size", "support", "zone", "band"),
    [
        (1.4, "medium", "rigid", "A", "ok"),  # an edge belongs to the lower zone
        (1.41, "medium", "rigid", "B", "ok"),
        (4.5, "medium", "rigid", "C", "watch"),
        (4.6, "medium", "rigid", "D", "high"),
        (4.6, "medium", "flexible", "C", "watch"),  # a softer mounting is allowed to move more
        (4.6, "small", "flexible", "D", "high"),
        (3.0, "large", "flexible", "A", "ok"),
    ],
)
def test_a_reading_falls_in_its_zone(client, velocity, size, support, zone, band):
    who = login(client)

    body = READING | {"velocity": velocity, "size": size, "support": support}
    result = client.post(URL, json=body, headers=who).json()

    assert (result["zone"], result["band"]) == (zone, band)
    (listed,) = client.get("/api/v1/checks", headers=who).json()["items"]
    assert (listed["kind"], listed["asset"], listed["facts"]["zone"]) == ("vibration", "Fan 2", zone)


@pytest.mark.parametrize("velocity", [-1, 1001, "nan", "inf", "fast"])
def test_an_impossible_reading_is_refused_in_words(client, velocity):
    response = client.post(URL, json=READING | {"velocity": velocity}, headers=login(client))

    assert response.status_code == 422 and "Vibration speed" in str(response.json()["errors"])


def test_a_session_is_needed(client):
    assert client.post(URL, json=READING).status_code == 401
