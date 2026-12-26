"""Reading disk reports, and the hard disk model on made-up drives."""

import json
import time

import numpy as np
import pandas as pd
import pytest

from foresight_ml.disks import features, predict, report

SMARTCTL = """smartctl 7.4 2023-08-01 r5530 [x86_64-linux-6.8.0] (local build)
=== START OF INFORMATION SECTION ===
Device Model:     ST4000DM004-2CV104
Serial Number:    XXXXXXXX
User Capacity:    4,000,787,030,016 bytes [4.00 TB]
Rotation Rate:    5425 rpm

ID# ATTRIBUTE_NAME          FLAG     VALUE WORST THRESH TYPE      UPDATED  WHEN_FAILED RAW_VALUE
  1 Raw_Read_Error_Rate     0x000f   080   064   006    Pre-fail  Always       -       96532104
  5 Reallocated_Sector_Ct   0x0033   100   100   010    Pre-fail  Always       -       16
  9 Power_On_Hours          0x0032   085   085   000    Old_age   Always       -       13514h+31m+06.118s
188 Command_Timeout         0x0032   100   099   000    Old_age   Always       -       0 0 3
194 Temperature_Celsius     0x0022   033   052   000    Old_age   Always       -       33 (0 17 0 0 0)
197 Current_Pending_Sector  0x0012   100   100   000    Old_age   Always       -       8
"""

CRYSTAL = """----------------------------------------------------------------------------
 (1) ST1000LM035-1RK172 : 1000.2 GB [0/0/0, pd1]
----------------------------------------------------------------------------
           Model : ST1000LM035-1RK172
       Disk Size : 1000.2 GB (8.4/137.4/1000.2/1000.2)
   Rotation Rate : 5400 RPM
  Power On Hours : 14940 hours

-- S.M.A.R.T. --------------------------------------------------------------
ID Cur Wor Thr RawValues(6) Attribute Name
01 _80 _64 __6 000005A3B1C2 Read Error Rate
05 100 100 _10 000000000010 Reallocated Sectors Count
09 _83 _83 __0 000000003A5C Power-On Hours
C2 _67 _52 __0 001400000021 Temperature
C5 100 100 __0 000000000008 Current Pending Sector Count

-- IDENTIFY_DEVICE ---------------------------------------------------------
"""


def test_smartctl_text_is_read():
    read = report.parse(SMARTCTL)

    assert read.model == "ST4000DM004-2CV104" and not read.solid_state
    assert read.capacity_tb == pytest.approx(4.0, rel=0.001)
    assert read.attributes[5] == 16 and read.attributes[197] == 8
    assert read.attributes[9] == 13514 and read.attributes[188] == 3 and read.attributes[194] == 33


def test_crystaldiskinfo_text_is_read():
    read = report.parse(CRYSTAL)

    assert read.model == "ST1000LM035-1RK172" and read.capacity_tb == pytest.approx(1.0002)
    assert read.attributes[5] == 16 and read.attributes[9] == 14940 and read.attributes[197] == 8
    assert features.row(read.attributes, 1.0)[0, features.SMART.index(194)] == 33


def test_smartctl_json_is_read():
    text = json.dumps(
        {
            "model_name": "WDC WD40EFRX",
            "user_capacity": {"bytes": 4_000_787_030_016},
            "rotation_rate": 5400,
            "ata_smart_attributes": {"table": [{"id": 197, "raw": {"value": 2, "string": "2"}}]},
        }
    )

    assert report.parse(text).attributes == {197: 2.0}


def test_the_brief_layout_is_read():
    text = (
        "  5 Reallocated_Sector_Ct   PO--CK   100   100   010    -    16\n197 Pending POSR-K 100 100 000 - 3"
    )

    assert report.parse(text).attributes == {5: 16.0, 197: 3.0}


@pytest.mark.parametrize(
    "line",
    [
        "User Capacity: " + " " * 90_000,
        "Model:" + " " * 90_000 + "a",
        "Model:a" + " " * 90_000,
        "9" * 90_000,
        "5 a " + "9 " * 45_000,
        "\n" * 90_000,
        "User Capacity: " + "9" * 90_000 + " bytes",
    ],
)
def test_a_crafted_paste_is_answered_at_once(line):
    started = time.perf_counter()

    read = report.parse(line + "\n" + SMARTCTL)

    assert time.perf_counter() - started < 1 and read.attributes[5] == 16


def test_numbers_that_cannot_be_true_are_left_out():
    text = json.dumps(
        {
            "user_capacity": {"bytes": 10**30},
            "ata_smart_attributes": {
                "table": [{"id": 5, "raw": {"value": float("inf")}}, {"id": 197, "raw": {"value": 2}}]
            },
        }
    )

    read = report.parse(text)

    assert read.attributes == {197: 2.0} and read.capacity_tb is None
    assert report.parse(CRYSTAL.replace("1000.2 GB (", "1.2.3 GB (")).capacity_tb is None


def test_a_solid_state_disk_is_recognised():
    assert report.parse("Rotation Rate: Solid State Device\n" + SMARTCTL.split("Rotation")[0]).solid_state


@pytest.mark.parametrize(
    "text", ["hello", "{not json", '{"ata_smart_attributes": {"table": [{}]}}', "[1, 2]"]
)
def test_other_text_is_refused_with_advice(text):
    with pytest.raises(report.UnreadableReport, match="smartctl"):
        report.parse(text)


def test_a_probability_is_corrected_for_the_rows_left_out():
    assert predict.corrected(0.5, 0.005) == pytest.approx(0.005 / 1.005)
    assert predict.corrected(0.0, 0.005) == 0 and predict.corrected(1.0, 0.005) == pytest.approx(1)


def test_packed_fields_are_unpacked():
    row = features.row({194: 33 + (20 << 16), 188: (3 << 16) + 2}, None)[0]

    assert row[features.SMART.index(194)] == 33 and row[features.SMART.index(188)] == 2
    assert np.isnan(row[-1])


def quarter(path, seed):
    """Failing drives have bad sectors more often than healthy ones."""
    rng = np.random.default_rng(seed)
    failing = rng.random(2000) < 0.2
    frame = pd.DataFrame(
        {
            "serial_number": [f"d{i // 4}" for i in range(2000)],
            "model": "ST4000",
            "capacity_bytes": 4e12,
            "days_left": np.where(failing, 3, -1),
        }
    )
    for attribute in features.SMART:
        frame[f"smart_{attribute}_raw"] = rng.integers(0, 3, 2000).astype(float)
    frame["smart_5_raw"] = np.where(failing, rng.integers(0, 90, 2000), 0)
    frame.to_parquet(path)
    return path


def test_a_saved_disk_model_never_gets_safer_with_more_bad_sectors(tmp_path):
    pytest.importorskip("pyarrow")
    from foresight_ml.disks import train

    files = [quarter(tmp_path / f"q{i}.parquet", i) for i in range(3)]
    settings = {
        "max_rounds": 100,
        "trees": {"objective": "binary", "metric": "auc", "learning_rate": 0.1, "verbose": -1},
        "false_alarms": {"watch": 0.05, "high": 0.005},
    }
    metrics = train.main(files[:1], files[1], files[2], tmp_path / "out", settings)
    model = predict.DiskModel(tmp_path / "out")

    risks = [model.assess({5: n, 197: 0}, 4.0).probability for n in (0, 1, 10, 1000)]

    assert metrics["model"]["roc_auc"] > 0.9
    assert risks == sorted(risks)
    assert model.assess({5: 80}, 4.0).reasons[0][0] == "smart_5"
    assert model.assess({187: 1, 197: 1}, 4.0).band == "high"
