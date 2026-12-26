"""What is read off the machine, and the physics the failures follow."""

import numpy as np

INPUTS = ["air_k", "process_k", "speed_rpm", "torque_nm", "wear_min", "grade"]
GRADES = {"L": 0, "M": 1, "H": 2}  # quality grade of the part being made
FEATURES = [*INPUTS, "temp_gap_k", "power_w", "strain"]
# the modes the readings can explain; tool-wear and random failures cannot be predicted from them
MODES = {"HDF": "heat", "PWF": "power", "OSF": "overstrain"}


def table(rows: np.ndarray) -> np.ndarray:
    """Rows in INPUTS order, plus the temperature difference, the power drawn and the strain on the tool."""
    air, process, speed, torque, wear, _ = np.asarray(rows, "float64").T
    return np.column_stack([rows, process - air, torque * speed * 2 * np.pi / 60, wear * torque])
