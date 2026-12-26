"""One row of model inputs per hourly reading, using only what was known at that moment."""

import numpy as np
import pandas as pd

SENSORS = ["volt", "rotate", "pressure", "vibration"]
COMPONENTS = ["comp1", "comp2", "comp3", "comp4"]
ERRORS = ["error1", "error2", "error3", "error4", "error5"]
FEATURES = [
    *SENSORS,
    *(f"{s}_mean3" for s in SENSORS),
    *(f"{s}_mean24" for s in SENSORS),
    *(f"{s}_std24" for s in SENSORS),
    *(f"{s}_mean72" for s in SENSORS),
    *(f"{s}_std72" for s in SENSORS),
    *ERRORS,
    *(f"{e}_week" for e in ERRORS),
    *(f"days_since_{c}" for c in COMPONENTS),
    "model",
    "age",
]
KEYS = ["datetime", "machineID"]


def _times(frame: pd.DataFrame) -> pd.DataFrame:
    return frame.assign(datetime=pd.to_datetime(frame.datetime).astype("datetime64[ns]"))


def build(
    telemetry: pd.DataFrame, errors: pd.DataFrame, maintenance: pd.DataFrame, machines: pd.DataFrame
) -> pd.DataFrame:
    """Columns KEYS + FEATURES. Readings are expected hourly; the other tables may be empty."""
    telemetry = _times(telemetry).sort_values(["machineID", "datetime"]).reset_index(drop=True)
    grouped = telemetry.groupby("machineID", sort=False)[SENSORS]
    parts = [telemetry[[*KEYS, *SENSORS]]]
    for hours in (3, 24, 72):
        rolling = grouped.rolling(hours, min_periods=1)
        parts.append(rolling.mean().reset_index(drop=True).add_suffix(f"_mean{hours}"))
        if hours > 3:
            parts.append(rolling.std().reset_index(drop=True).add_suffix(f"_std{hours}"))
    table = pd.concat(parts, axis=1)

    errors = _times(errors)
    counts = pd.crosstab([errors.machineID, errors.datetime], errors.errorID)
    counts = counts.reindex(columns=ERRORS, fill_value=0).reset_index()
    table = table.merge(counts, on=["machineID", "datetime"], how="left")
    for name in ERRORS:
        day = table[name].fillna(0).groupby(table.machineID, sort=False).rolling(24, min_periods=1).sum()
        table[name] = day.to_numpy()
        week = table.groupby("machineID", sort=False)[name].rolling(168, min_periods=1).max()
        table[f"{name}_week"] = week.to_numpy()

    table = table.sort_values("datetime", kind="stable")
    maintenance = _times(maintenance)
    for component in COMPONENTS:
        done = maintenance.loc[maintenance.comp == component, ["machineID", "datetime"]]
        done = done.astype({"machineID": table.machineID.dtype}).sort_values("datetime")
        done = done.assign(changed=done.datetime)
        table = pd.merge_asof(table, done, on="datetime", by="machineID", direction="backward")
        table[f"days_since_{component}"] = (table.datetime - table.pop("changed")).dt.total_seconds() / 86400

    machines = machines.assign(
        model=pd.to_numeric(machines.model.astype(str).str.removeprefix("model"), errors="coerce")
    )
    table = table.merge(machines[["machineID", "model", "age"]], on="machineID", how="left")
    table[FEATURES] = table[FEATURES].astype("float32").replace([np.inf, -np.inf], np.nan)
    return table[[*KEYS, *FEATURES]].sort_values(KEYS, kind="stable").reset_index(drop=True)
