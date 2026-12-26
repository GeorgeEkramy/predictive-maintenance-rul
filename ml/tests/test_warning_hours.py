import numpy as np

from foresight_ml.anomaly.evaluate import GAP, warning_hours


def alarm(*spans, rows=5000):
    out = np.zeros(rows, bool)
    for start, stop in spans:
        out[start:stop] = True
    return out


def test_only_the_alarm_that_led_into_the_failure_counts():
    start = 3600  # ten hours in, at one reading every ten seconds
    assert warning_hours(alarm((10, 50), (2880, 3700)), start) == 2.0  # not the early blip
    broken = alarm((2880, 3000), (3000 + GAP - 1, 3700))
    assert warning_hours(broken, start) == 2.0  # a short break is the same alarm
    assert warning_hours(alarm((10, 50), (3960, 4000)), start) == -1.0  # it only came an hour late
    assert warning_hours(alarm(), start) is None
