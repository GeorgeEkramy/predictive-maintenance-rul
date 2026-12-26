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


def test_a_climb_is_pointed_out_inside_a_good_zone(client):
    who = login(client)
    send = lambda velocity, asset="Fan 2": client.post(  # noqa: E731
        URL, json=READING | {"velocity": velocity, "asset": asset}, headers=who
    ).json()

    for velocity in (1.0, 1.1, 1.0):
        assert send(velocity)["usual"] is None
    small_step, climb = send(1.6), send(2.6)
    other = send(2.6, asset="Fan 3")

    assert (small_step["band"], small_step["usual"]) == ("ok", None)
    assert (climb["zone"], climb["band"], climb["usual"]) == ("B", "watch", 1.05)
    assert (other["band"], other["usual"]) == ("ok", None)


def test_a_machines_history_holds_only_its_own_checks(client):
    who = login(client)
    for asset in ("Fan 2", "Fan 3", "Fan 2"):
        client.post(URL, json=READING | {"asset": asset}, headers=who)

    listed = client.get("/api/v1/checks", params={"asset": "Fan 2"}, headers=who).json()

    assert listed["total"] == 2 and {c["asset"] for c in listed["items"]} == {"Fan 2"}


def test_a_session_is_needed(client):
    assert client.post(URL, json=READING).status_code == 401
