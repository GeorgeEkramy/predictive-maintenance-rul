"""The CWRU drive-end recordings: which file is which, and how to read it."""

from pathlib import Path

import numpy as np
from scipy.io import loadmat

from .features import resample

CLASSES = ["healthy", "inner", "ball", "outer"]
RPM = (1797, 1772, 1750, 1730)  # at motor loads of 0 to 3 horsepower
# file number -> (class, fault diameter in thousandths of an inch, motor load)
FILES = {n: ("healthy", 0, load) for load, n in enumerate((97, 98, 99, 100))}
for size, starts in ((7, (105, 118, 130)), (14, (169, 185, 197)), (21, (209, 222, 234))):
    for label, first in zip(CLASSES[1:], starts, strict=True):
        FILES |= {first + load: (label, size, load) for load in range(4)}


def read(folder: Path, number: int) -> tuple[np.ndarray, float]:
    """The recording at the common sampling rate, and the shaft speed."""
    label, _, load = FILES[number]
    content = loadmat(folder / f"{number}.mat")
    keys = sorted(k for k in content if k.endswith("DE_time"))
    key = next((k for k in keys if f"{number:03d}" in k), keys[0])
    signal = content[key].ravel().astype(float)
    # the healthy baselines were recorded at 48 kHz, the faults used here at 12 kHz
    signal = resample(signal, 48_000 if label == "healthy" else 12_000)
    speed = [k for k in content if k.endswith("RPM")]
    return signal, float(content[speed[0]].ravel()[0]) if speed else float(RPM[load])
