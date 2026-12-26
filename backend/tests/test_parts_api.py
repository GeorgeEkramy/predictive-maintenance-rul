"""The replacement planner, on records with a known answer."""

import numpy as np
from conftest import login

URL = "/api/v1/parts/check"
COSTS = {"planned_cost": "100", "failure_cost": "1000", "look_ahead": "200", "asset": "Pump seal"}


def record(shape=3.0, parts=80, running=()):
    """Parts that wore out at about 1000 hours, then those still in service."""
    ages = 1000 * np.random.default_rng(3).weibull(shape, parts)
    lines = ["name,age,failed", *(f",{age:.1f},yes" for age in ages)]
    lines += [f"{name},{age},no" for name, age in running]
    return "\n".join(lines)


def send(client, who, text, **changes):
    files = {"history": ("parts.csv", text.encode(), "text/csv")}
    return client.post(URL, files=files, data=COSTS | changes, headers=who)


def test_wearing_parts_get_a_replacement_age_and_the_old_one_is_listed_first(client):
    who = login(client)
    running = [("Pump 1", 100), ("Pump 2", 950), ("<b>Pump 3</b>", 400)]

    result = send(client, who, record(running=running)).json()

    assert result["pattern"] == "wearout" and 200 < result["replace_at"] < 900 and result["saving"] > 0.2
    assert result["early_life_low"] <= result["early_life"] <= result["early_life_high"]
    assert [p["name"] for p in result["in_service"]] == ["Pump 2", "bPump 3/b", "Pump 1"]
    assert result["in_service"][0]["band"] == "high"
    listed = client.get("/api/v1/checks", headers=who).json()["items"]
    assert "Pump seal Pump 2" in {c["asset"] for c in listed}
    assert all(c["kind"] == "part" for c in listed)
    assert all(c["facts"]["due"] for c in listed)  # both are past the age to replace at


def test_a_risky_part_is_not_called_due_before_the_replacement_age(client):
    who = login(client)

    result = send(client, who, record(running=[("Pump 2", 950)]), planned_cost="990").json()

    assert result["replace_at"] is None or result["replace_at"] > 950
    (listed,) = client.get("/api/v1/checks", headers=who).json()["items"]
    assert listed["asset"] == "Pump seal Pump 2" and "due" not in listed["facts"]


def test_without_wear_no_schedule_is_suggested(client):
    result = send(client, login(client), record(shape=1.0)).json()

    assert result["replace_at"] is None and result["saving"] is None
    assert result["in_service"] == []


def test_a_record_that_cannot_be_used_is_explained(client):
    who = login(client)
    for text, words in [
        ("age,failed\n10,yes\n20,no", "Too little to learn from"),
        ("age,failed\n10,maybe", "must say yes or no"),
        ("age,failed\n-5,yes", "above zero"),
        ("age,failed\nsoon,yes", "holds no numbers"),
        ("hours,failed\n10,yes", "missing these columns"),
    ]:
        response = send(client, who, text)
        assert response.status_code == 422 and words in response.json()["message"], text
    assert send(client, who, record(), planned_cost="0").status_code == 422
    assert send(client, who, record(), look_ahead="inf").status_code == 422
    assert send(client, {}, record()).status_code == 401
