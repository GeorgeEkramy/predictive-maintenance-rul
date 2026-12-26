"""The fleet model on a made-up fleet where pressure rises and errors appear before a failure."""

import numpy as np
import pandas as pd
import pytest

from foresight_ml.fleet import features, predict, train

SETTINGS = {
    "horizon_hours": 24,
    "valid_from": "2015-03-01",
    "test_from": "2015-04-01",
    "max_rounds": 60,
    "trees": {"objective": "binary", "learning_rate": 0.1, "min_data_in_leaf": 20, "verbose": -1},
}


def fleet(folder, machines=6, days=120):
    """Each machine's component 3 fails every 20 days, after a day of high pressure and an error."""
    rng = np.random.default_rng(0)
    hours = pd.date_range("2015-01-01", periods=days * 24, freq="h")
    telemetry, errors, failures = [], [], []
    for machine in range(1, machines + 1):
        values = rng.normal([170, 450, 100, 40], [5, 10, 3, 2], (len(hours), 4))
        for day in range(10 + machine, days, 20):
            end = day * 24
            values[end - 30 : end, 2] += 30
            errors.append((hours[end - 20], machine, "error4"))
            failures.append((hours[end], machine, "comp3"))
            for component, sensor in (("comp1", 0), ("comp2", 1), ("comp4", 3)):
                other = (day - 5) * 24 + sensor
                values[other - 30 : other, sensor] += 25
                failures.append((hours[other], machine, component))
        telemetry.append(
            pd.DataFrame(values, columns=features.SENSORS).assign(datetime=hours, machineID=machine)
        )
    tables = {
        "telemetry": pd.concat(telemetry),
        "errors": pd.DataFrame(errors, columns=["datetime", "machineID", "errorID"]),
        "maint": pd.DataFrame(columns=["datetime", "machineID", "comp"]),
        "machines": pd.DataFrame({"machineID": range(1, machines + 1), "model": "model1", "age": 5}),
        "failures": pd.DataFrame(failures, columns=["datetime", "machineID", "failure"]),
    }
    for name, frame in tables.items():
        frame.to_csv(folder / f"PdM_{name}.csv", index=False)
    return tables


@pytest.fixture(scope="module")
def trained(tmp_path_factory):
    folder = tmp_path_factory.mktemp("fleet")
    tables = fleet(folder)
    metrics = train.main(folder, folder / "out", SETTINGS)
    return tables, metrics, predict.FleetModel(folder / "out")


def test_inputs_never_use_later_readings(trained):
    tables = trained[0]
    rest = [tables[n] for n in ("errors", "maint", "machines")]
    telemetry = tables["telemetry"]

    whole = features.build(telemetry, *rest)
    cut = telemetry[telemetry.datetime < "2015-02-01"]
    early = features.build(cut, *rest)

    same = whole[whole.datetime < "2015-02-01"].reset_index(drop=True)
    pd.testing.assert_frame_equal(early, same)


def test_the_failing_machine_is_ranked_first_with_its_reason(trained):
    tables, metrics, model = trained
    telemetry = tables["telemetry"]
    # machine 2's component 3 fails on day 32: look three hours before
    until = telemetry.datetime <= pd.Timestamp("2015-01-01") + pd.Timedelta(hours=32 * 24 - 3)

    ranked = model.assess(telemetry[until], tables["errors"], tables["maint"], tables["machines"])

    assert metrics["comp3"]["failures_warned"] == metrics["comp3"]["failures"] > 0
    assert ranked[0].machine == 2 and "comp3" in ranked[0].alarms
    assert any(name.startswith(("pressure", "error4")) for name, _, _ in ranked[0].reasons)
