"""Backblaze Drive Stats: cut a quarter's archive down, and load what was cut.

    python -m foresight_ml.disks.data data_Q1_2026.zip bb_Q1_2026.parquet

Kept: the last 30 days of every drive that failed and a random 1 in 200 of the other drive-days. The
archive is only read through zipfile; nothing in it is extracted or run.
"""

import re
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

from .features import FEATURES, SMART, normalise

HEALTHY_SHARE = 0.005  # of the healthy drive-days, how many are kept
HORIZON = 30  # days before a failure that count as "about to fail"
KEEP = ["date", "serial_number", "model", "capacity_bytes", "failure", *[f"smart_{i}_raw" for i in SMART]]
DAY = re.compile(r"(?:^|/)\d{4}-\d{2}-\d{2}\.csv$")
SOLID_STATE = r"SSD|^CT\d|^MTFD|Micron|^DELLBOSS"


def reduce(archive: Path, target: Path, seed: int = 0) -> None:
    rng = np.random.default_rng(seed)
    with zipfile.ZipFile(archive) as z:
        days = sorted(n for n in z.namelist() if DAY.search(n) and "__MACOSX" not in n)
        failed = {}
        for name in days:
            with z.open(name) as f:
                d = pd.read_csv(f, usecols=["date", "serial_number", "failure"])
            for serial, date in d.loc[d.failure == 1, ["serial_number", "date"]].itertuples(index=False):
                failed[serial] = pd.Timestamp(date)
        kept = []
        for name in days:
            with z.open(name) as f:
                d = pd.read_csv(f, usecols=lambda c: c in KEEP)
            failing = d.serial_number.isin(failed)
            part = d[failing]
            left = (part.serial_number.map(failed) - pd.to_datetime(part.date)).dt.days
            kept.append(part[(left >= 0) & (left < HORIZON)].assign(days_left=left))
            kept.append(d[~failing & (rng.random(len(d)) < HEALTHY_SHARE)].assign(days_left=-1))
    out = pd.concat(kept, ignore_index=True)
    out.to_parquet(target, index=False)
    print(f"{len(days)} days, {len(failed)} failures, {len(out)} rows kept")


def load(paths: list[Path]) -> tuple[np.ndarray, np.ndarray, pd.Series]:
    """Inputs, "failed within 30 days" and the drive of every row, spinning disks only."""
    d = pd.concat([pd.read_parquet(p) for p in paths], ignore_index=True)
    d = d[~d.model.str.contains(SOLID_STATE, case=False, regex=True) & (d.capacity_bytes > 1e11)]
    empty = pd.Series(np.nan, index=d.index)
    columns = [d.get(f"smart_{i}_raw", empty) for i in SMART]
    rows = np.column_stack([*columns, d.capacity_bytes / 1e12])
    assert rows.shape[1] == len(FEATURES)  # noqa: S101
    return normalise(rows), (d.days_left >= 0).to_numpy(), d.serial_number.reset_index(drop=True)


if __name__ == "__main__":
    reduce(Path(sys.argv[1]), Path(sys.argv[2]))
