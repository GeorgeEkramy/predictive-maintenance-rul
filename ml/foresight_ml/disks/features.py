"""The model's inputs, the same whether they come from the training data or from somebody's report."""

import numpy as np

# Attributes that mean much the same on every maker's disk. 1 and 7 are left out: some makers pack
# other numbers into them.
SMART = [3, 4, 5, 9, 10, 12, 187, 188, 192, 193, 194, 197, 198, 199]
FEATURES = [*(f"smart_{i}" for i in SMART), "capacity_tb"]
ERRORS = [5, 187, 188, 197, 198]  # counts of things going wrong: more of them never means safer


def normalise(rows: np.ndarray) -> np.ndarray:
    """Rows in FEATURES order, with the fields that pack several numbers reduced to the one we mean."""
    rows = np.array(rows, dtype="float64")
    temperature, timeouts = SMART.index(194), SMART.index(188)
    # some disks keep the lowest and highest temperature seen in the upper bytes
    hot = rows[:, temperature] > 200
    rows[hot, temperature] %= 256
    rows[:, timeouts] %= 65536
    return rows.astype("float32")


def row(attributes: dict[int, float], capacity_tb: float | None) -> np.ndarray:
    """One disk's inputs. What it does not report stays unknown, which the model can handle."""
    values = [attributes.get(i, np.nan) for i in SMART]
    return normalise(np.array([[*values, np.nan if capacity_tb is None else capacity_tb]]))
