import numpy as np
import pytest

from foresight_ml.lifetimes import weibull


def record(shape, scale, parts=400, watched_for=None, seed=1):
    ages = scale * np.random.default_rng(seed).weibull(shape, parts)
    failed = np.ones(parts, bool)
    if watched_for is not None:  # parts still running when the record was taken
        failed = ages <= watched_for
        ages = np.minimum(ages, watched_for)
    return ages, failed


def test_the_fit_recovers_known_parts_even_when_many_are_still_running():
    ages, failed = record(2.5, 1000, watched_for=800)
    assert (~failed).sum() > 150  # a real share is still running
    life = weibull.fit(ages, failed)
    assert life.shape == pytest.approx(2.5, rel=0.12) and life.scale == pytest.approx(1000, rel=0.05)
    assert weibull.pattern(weibull.spread(ages, failed)) == "wearout"


def test_the_chosen_age_is_cheaper_than_its_neighbours_and_than_waiting():
    life = weibull.Weibull(3.0, 1000)
    found = weibull.plan(life, planned_cost=100, failure_cost=1000)

    def rate(age):
        ages = np.linspace(0, age, 20_000)
        alive = life.survival(ages)
        used = np.sum((alive[1:] + alive[:-1]) / 2 * np.diff(ages))
        return (100 * alive[-1] + 1000 * (1 - alive[-1])) / used

    best = rate(found.replace_at)
    assert best < rate(found.replace_at * 0.9) and best < rate(found.replace_at * 1.1)
    assert found.saving == pytest.approx(1 - best / (1000 / life.mean()), abs=0.01)


def test_no_planned_replacement_without_wear_or_without_a_reason():
    assert weibull.plan(weibull.Weibull(0.8, 1000), 100, 1000) is None  # new parts fail most
    assert weibull.plan(weibull.Weibull(3.0, 1000), 100, 100) is None  # a failure costs no more


def test_chance_of_failing_soon_grows_with_age_when_parts_wear():
    life = weibull.Weibull(2.5, 1000)
    young, old = life.chance_within([100, 900], 100)
    assert 0 < young < old < 1


def test_a_record_that_cannot_say_anything_is_refused():
    with pytest.raises(weibull.NotEnoughToFit):
        weibull.fit(np.array([10.0, 20, 30, 40]), np.array([True, True, False, False]))
    with pytest.raises(weibull.NotEnoughToFit):
        weibull.fit(np.full(5, 100.0), np.ones(5, bool))
