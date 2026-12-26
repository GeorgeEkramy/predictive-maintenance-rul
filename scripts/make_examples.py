"""Small files the web pages can be tried with: made up, except the engines.

python scripts/make_examples.py [folder with NASA's C-MAPSS files]
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

out = Path(__file__).resolve().parents[1] / "frontend" / "public" / "examples"
out.mkdir(parents=True, exist_ok=True)
rng = np.random.default_rng(7)


def write(name: str, frame: pd.DataFrame, **options) -> None:
    frame.to_csv(out / name, index=False, lineterminator="\n", **options)


# A bearing with a damaged outer race: a ringing knock each time a ball passes it.
rate, rpm, every = 12_000, 1750, 1 / (3.5848 * 1750 / 60)
t = np.arange(rate) / rate
since = t % every
knocks = np.exp(-since * 900) * np.sin(2 * np.pi * 3200 * since)
signal = rng.normal(0, 0.05, len(t)) + 0.05 * np.sin(2 * np.pi * rpm / 60 * t) + knocks
(out / "bearing.csv").write_text("\n".join(f"{v:.4f}" for v in signal) + "\n", encoding="utf-8", newline="\n")

# A pump whose temperature starts to run away from its load two thirds of the way through.
rows = 3000
load = 50 + 20 * np.sin(np.arange(rows) / 40) + rng.normal(0, 1, rows)
temperature = 30 + load * 0.5 + rng.normal(0, 0.5, rows)
temperature[2000:] += np.linspace(0, 40, rows - 2000)
write(
    "log.csv",
    pd.DataFrame(
        {
            "time": pd.date_range("2026-03-01", periods=rows, freq="min").strftime("%Y-%m-%d %H:%M"),
            "current": (load * 0.2 + rng.normal(0, 0.2, rows)).round(2),
            "temperature": temperature.round(2),
            "pressure": (8 + rng.normal(0, 0.1, rows)).round(2),
        }
    ),
)

# Five machines over four days; machine 2 starts to shake, machine 4's voltage climbs.
hours = 96
telemetry = []
for machine in range(1, 6):
    frame = pd.DataFrame(
        {
            "datetime": pd.date_range("2026-03-01", periods=hours, freq="h"),
            "machineID": machine,
            "volt": rng.normal(170, 10, hours),
            "rotate": rng.normal(447, 30, hours),
            "pressure": rng.normal(100, 8, hours),
            "vibration": rng.normal(40, 3, hours),
        }
    )
    if machine == 2:
        frame.loc[hours - 24 :, "vibration"] += 25
        frame.loc[hours - 24 :, "rotate"] -= 20
    if machine == 4:
        frame.loc[hours - 24 :, "volt"] += 45
    telemetry.append(frame)
write("telemetry.csv", pd.concat(telemetry), float_format="%.2f")
write(
    "errors.csv",
    pd.DataFrame(
        {
            "datetime": ["2026-03-04 10:00:00", "2026-03-04 14:00:00"],
            "machineID": [2, 4],
            "errorID": ["error5", "error1"],
        }
    ),
)
write(
    "maintenance.csv",
    pd.DataFrame(
        {
            "datetime": [
                "2026-01-10 06:00:00",
                "2026-02-20 06:00:00",
                "2026-01-25 06:00:00",
                "2026-02-05 06:00:00",
            ],
            "machineID": [1, 2, 3, 4],
            "comp": ["comp2", "comp4", "comp3", "comp1"],
        }
    ),
)
write(
    "machines.csv",
    pd.DataFrame(
        {
            "machineID": range(1, 6),
            "model": ["model3", "model4", "model3", "model2", "model1"],
            "age": [18, 7, 8, 14, 3],
        }
    ),
)

# A desktop disk that has started to lose sectors.
(out / "disk.txt").write_text(
    """smartctl 7.4 2023-08-01 r5530 [x86_64-linux-6.8.0] (local build)
=== START OF INFORMATION SECTION ===
Device Model:     ST4000DM004-2CV104
User Capacity:    4,000,787,030,016 bytes [4.00 TB]
Rotation Rate:    5425 rpm

ID# ATTRIBUTE_NAME          FLAG     VALUE WORST THRESH TYPE      UPDATED  WHEN_FAILED RAW_VALUE
  3 Spin_Up_Time            0x0003   096   095   000    Pre-fail  Always       -       0
  4 Start_Stop_Count        0x0032   100   100   020    Old_age   Always       -       1302
  5 Reallocated_Sector_Ct   0x0033   098   098   010    Pre-fail  Always       -       328
  9 Power_On_Hours          0x0032   070   070   000    Old_age   Always       -       26514
 10 Spin_Retry_Count        0x0013   100   100   097    Pre-fail  Always       -       0
 12 Power_Cycle_Count       0x0032   100   100   020    Old_age   Always       -       842
187 Reported_Uncorrect      0x0032   088   088   000    Old_age   Always       -       12
188 Command_Timeout         0x0032   100   099   000    Old_age   Always       -       0 0 3
193 Load_Cycle_Count        0x0032   052   052   000    Old_age   Always       -       96110
194 Temperature_Celsius     0x0022   036   052   000    Old_age   Always       -       36 (0 17 0 0 0)
197 Current_Pending_Sector  0x0012   100   100   000    Old_age   Always       -       24
198 Offline_Uncorrectable   0x0010   100   100   000    Old_age   Offline      -       24
199 UDMA_CRC_Error_Count    0x003e   200   200   000    Old_age   Always       -       0
""",
    encoding="utf-8",
    newline="\n",
)
# Three jet engines with about 10, 60 and 120 flights left, from NASA's C-MAPSS test runs (public domain).
if len(sys.argv) > 1:
    data = Path(sys.argv[1])
    runs, left = np.loadtxt(data / "test_FD001.txt"), np.loadtxt(data / "RUL_FD001.txt")
    picks = [int(np.argmin(np.abs(left - flights))) + 1 for flights in (10, 60, 120)]
    np.savetxt(out / "engines.txt", runs[np.isin(runs[:, 0], picks)], fmt="%.8g", newline="\n")

for file in sorted(out.iterdir()):
    print(file.name, file.stat().st_size)

# Pump seals that wear out at around 4,000 hours; twelve are still in their pumps.
rng = np.random.default_rng(12)
gone = pd.DataFrame({"name": "", "age": (4000 * rng.weibull(3.0, 30)).round(), "failed": "yes"})
fitted = [300, 650, 900, 1200, 1500, 1800, 2100, 2400, 2700, 3000, 3400, 3900]
still = pd.DataFrame({"name": [f"Pump {i + 1}" for i in range(12)], "age": fitted, "failed": "no"})
write("parts.csv", pd.concat([gone, still]))
