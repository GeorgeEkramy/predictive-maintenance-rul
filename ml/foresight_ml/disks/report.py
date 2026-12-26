"""Read what disk tools print: smartctl (its text or ``-j`` JSON) and CrystalDiskInfo (Edit > Copy)."""

import json
import re
from dataclasses import dataclass

from .features import ERRORS


class UnreadableReport(ValueError):
    """The message is meant for the person who pasted the text."""


@dataclass(frozen=True)
class Report:
    attributes: dict[int, float]  # raw value by SMART attribute number
    capacity_tb: float | None
    model: str
    solid_state: bool


# "  5 Reallocated_Sector_Ct 0x0033 100 100 010 Pre-fail Always - 0", and the shorter "-f brief" layout.
SMARTCTL = re.compile(
    r"^\s*(\d{1,3})\s+[\w/-]+\s+(?:0x[0-9a-fA-F]{4}\s+\d+\s+\d+\s+[\d-]+\s+\S+\s+\S+\s+\S+"
    r"|[POSRCK-]{6}\s+\d+\s+\d+\s+[\d-]+\s+\S+)\s+(\d[^\r\n]*)$",
    re.M,
)
# "05 100 100 _10 000000000000 Reallocated Sectors Count"
CRYSTAL = re.compile(r"^([0-9A-F]{2}) [_\d]{3} [_\d]{3} [_\d]{3} ([0-9A-F]{12}) ", re.M)


def parse(text: str) -> Report:
    text = text.strip()
    report = _from_json(text) if text.startswith("{") else _from_text(text)
    if not report.solid_state and not set(report.attributes) & set(ERRORS):
        raise UnreadableReport(
            "No disk health figures were found. Paste the whole report from smartctl -a, smartctl -j -a "
            "or CrystalDiskInfo (Edit, then Copy)."
        )
    return report


def _from_json(text: str) -> Report:
    try:
        data = json.loads(text)
        table = data.get("ata_smart_attributes", {}).get("table", [])
        attributes = {int(a["id"]): float(a["raw"]["value"]) for a in table}
        size = data.get("user_capacity", {}).get("bytes")
        solid = data.get("rotation_rate") == 0 or "nvme_smart_health_information_log" in data
        return Report(attributes, size / 1e12 if size else None, str(data.get("model_name", ""))[:80], solid)
    except (ValueError, KeyError, TypeError, AttributeError, RecursionError) as error:
        raise UnreadableReport(
            "That looks like JSON but not like the output of smartctl -j -a. Paste it whole."
        ) from error


def _from_text(text: str) -> Report:
    first = CRYSTAL.search(text)
    attributes = {}
    if first:  # CrystalDiskInfo can list several disks: keep the first table only
        for line in text[first.start() :].splitlines():
            if not (match := CRYSTAL.match(line)):
                break
            attributes[int(match[1], 16)] = float(int(match[2], 16))
    else:
        for number, raw in SMARTCTL.findall(text):
            words = re.match(r"(\d+) (\d+) (\d+)\s*$", raw)
            # three 16-bit counters are printed highest first: the last is the one that counts
            value = words[3] if number == "188" and words else re.match(r"\d+", raw)[0]
            attributes[int(number)] = float(value)
    head = text[: first.start()] if first else text
    size = re.findall(r"User Capacity:\s+([\d,. ]+?) bytes", head)
    disk = re.findall(r"Disk Size : ([\d.]+) (GB|TB)", head)
    capacity = None
    if size:
        capacity = int(re.sub(r"\D", "", size[-1])) / 1e12
    elif disk:
        capacity = float(disk[-1][0]) / (1000 if disk[-1][1] == "GB" else 1)
    model = re.findall(r"^\s*(?:Device Model|Model Number|Model) ?:\s*(.+?)\s*$", head, re.M)
    solid = bool(
        re.search(r"Solid State Device|NVMe (?:Version|Log)|Rotation Rate : -+ \(SSD\)|NVM Express", text)
    )
    return Report(attributes, capacity, (model[-1] if model else "")[:80], solid)
