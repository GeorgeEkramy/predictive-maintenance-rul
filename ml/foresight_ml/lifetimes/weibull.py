"""A Weibull fit to lifetimes, counting parts that are still running, and the cheapest age to replace at."""

from dataclasses import dataclass

import numpy as np
from scipy.optimize import brentq
from scipy.special import gamma

MIN_FAILURES = 3
SHAPES = (0.05, 50.0)  # the range the shape is looked for in
RESAMPLES = 200
WORTH = 0.02  # a planned replacement must save at least this share to be suggested
GRID = 4000


class NotEnoughToFit(ValueError):
    """The record holds too few, or too similar, failures to say how long the part lasts."""


@dataclass(frozen=True)
class Weibull:
    shape: float  # below 1 failures come early, above 1 they come with wear
    scale: float  # the age by which 63% have failed

    def survival(self, age) -> np.ndarray:
        return np.exp(-((np.asarray(age, float) / self.scale) ** self.shape))

    def mean(self) -> float:
        return float(self.scale * gamma(1 + 1 / self.shape))

    def age_when(self, share_failed: float) -> float:
        return float(self.scale * (-np.log1p(-share_failed)) ** (1 / self.shape))

    def chance_within(self, age, ahead: float) -> np.ndarray:
        """For a part that has reached ``age``: the chance it fails within the next ``ahead``."""
        age = np.asarray(age, float)
        hazard = ((age + ahead) / self.scale) ** self.shape - (age / self.scale) ** self.shape
        return -np.expm1(-hazard)


def fit(ages: np.ndarray, failed: np.ndarray) -> Weibull:
    """Maximum likelihood. A part still running counts as having lasted at least its age."""
    ages, failed = np.asarray(ages, float), np.asarray(failed, bool)
    count = int(failed.sum())
    if count < MIN_FAILURES:
        raise NotEnoughToFit
    unit = ages / ages.max()  # keeps the powers from overflowing
    logs = np.log(unit)
    mean_log = logs[failed].mean()

    def slope(shape: float) -> float:
        weights = unit**shape
        return float((weights * logs).sum() / weights.sum() - 1 / shape - mean_log)

    if slope(SHAPES[0]) >= 0 or slope(SHAPES[1]) <= 0:  # every failure at practically one age
        raise NotEnoughToFit
    shape = brentq(slope, *SHAPES)
    return Weibull(float(shape), float(ages.max() * ((unit**shape).sum() / count) ** (1 / shape)))


def spread(ages: np.ndarray, failed: np.ndarray, seed: int = 0) -> list[Weibull]:
    """Fits to resampled records: how far the answer would move with a different sample of parts."""
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(RESAMPLES):
        picked = rng.integers(0, len(ages), len(ages))
        try:
            out.append(fit(ages[picked], failed[picked]))
        except NotEnoughToFit:
            continue
    return out


def pattern(fits: list[Weibull]) -> str:
    """``wearout``, ``early`` or ``unclear``: named only when 8 resamples in 10 agree."""
    if not fits:
        return "unclear"
    low, high = np.quantile([f.shape for f in fits], [0.1, 0.9])
    return "wearout" if low > 1.1 else "early" if high < 0.9 else "unclear"


@dataclass(frozen=True)
class Plan:
    replace_at: float  # replace a part that reaches this age without failing
    saving: float  # share of the cost per unit of use saved, against waiting for the failure


def plan(life: Weibull, planned_cost: float, failure_cost: float) -> Plan | None:
    """The age-replacement policy that costs least per unit of use, or None if waiting is as good."""
    if failure_cost <= planned_cost or life.shape <= 1:
        return None
    ages = np.linspace(0, life.age_when(0.999), GRID)
    alive = life.survival(ages)
    used = np.concatenate([[0], np.cumsum((alive[1:] + alive[:-1]) / 2 * np.diff(ages))])
    rate = (planned_cost * alive[1:] + failure_cost * (1 - alive[1:])) / used[1:]
    best = int(np.argmin(rate))
    saving = 1 - rate[best] / (failure_cost / life.mean())
    return Plan(float(ages[best + 1]), float(saving)) if saving >= WORTH else None
