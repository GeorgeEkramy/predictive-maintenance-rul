"""Read what disk tools print: smartctl (its text or ``-j`` JSON) and CrystalDiskInfo (Edit > Copy)."""

import contextlib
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


# "05 100 100 _10 000000000000 Reallocated Sectors Count"
CRYSTAL = re.compile(r"^([0-9A-F]{2}) [_\d]{3} [_\d]{3} [_\d]{3} ([0-9A-F]{12}) ", re.M)


# Every pasted line is cut to this: no line of a real report is longer, and nothing below slows down on it.
LINE = 300
BRIEF_FLAGS = set("POSRCK-")
SIZES = {"GB": 1000, "TB": 1}


def parse(text: str) -> Report:
    text = text.strip()
    report = _sane(_from_json(text) if text.startswith("{") else _from_text(text))
    if not report.solid_state and not set(report.attributes) & set(ERRORS):
        raise UnreadableReport(
            "No disk health figures were found. Paste the whole report from smartctl -a, smartctl -j -a "
            "or CrystalDiskInfo (Edit, then Copy)."
        )
    return report


def _sane(report: Report) -> Report:
    """Pasted numbers that cannot be true (huge, negative, not a number) count as not reported."""
    attributes = {k: v for k, v in report.attributes.items() if 0 <= v < 1e15}
    capacity = report.capacity_tb if report.capacity_tb and 0 < report.capacity_tb < 1000 else None
    return Report(attributes, capacity, report.model, report.solid_state)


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


def _attribute(words: list[str]) -> tuple[int, float] | None:
    """One row of smartctl's table, in its full or its "-f brief" layout:

    5 Reallocated_Sector_Ct 0x0033 100 100 010 Pre-fail Always - 0
    5 Reallocated_Sector_Ct PO--CK 100 100 010 - 0
    """
    if len(words) < 8 or not words[0].isdecimal() or len(words[0]) > 3:
        return None
    if not (words[3].isdecimal() and words[4].isdecimal()):
        return None
    if words[2].startswith("0x"):
        raw = words[9:]
    elif len(words[2]) == 6 and set(words[2]) <= BRIEF_FLAGS:
        raw = words[7:]
    else:
        return None
    if not raw or not raw[0][0].isdecimal():
        return None
    number = int(words[0])
    # three 16-bit counters are printed highest first: the last is the one that counts
    if number == 188 and len(raw) == 3 and all(w.isdecimal() for w in raw):
        return number, float(raw[2])
    end = next((i for i, c in enumerate(raw[0]) if not c.isdecimal()), len(raw[0]))  # "13514h+31m" is 13514
    return number, float(raw[0][:end])


def _capacity(lines: list[str]) -> float | None:
    """In terabytes; the last one printed wins."""
    found = None
    for line in lines:
        _, label, rest = line.partition("User Capacity:")
        if label and "bytes" in rest:
            digits = "".join(c for c in rest.partition("bytes")[0] if c.isdecimal())
            if digits:
                found = int(digits) / 1e12
            continue
        _, label, rest = line.partition("Disk Size : ")
        words = rest.split()
        if label and len(words) > 1 and words[1] in SIZES:
            with contextlib.suppress(ValueError):
                found = float(words[0]) / SIZES[words[1]]
    return found


def _from_text(text: str) -> Report:
    lines = [line[:LINE] for line in text.splitlines()]
    attributes: dict[int, float] = {}
    first = next((i for i, line in enumerate(lines) if CRYSTAL.match(line)), None)
    if first is None:
        for line in lines:
            if found := _attribute(line.split()):
                attributes[found[0]] = found[1]
    else:  # CrystalDiskInfo can list several disks: keep the first table only
        for line in lines[first:]:
            if not (match := CRYSTAL.match(line)):
                break
            attributes[int(match[1], 16)] = float(int(match[2], 16))
    head = lines if first is None else lines[:first]
    model = ""
    for line in head:
        key, colon, value = line.partition(":")
        if colon and key.strip() in ("Device Model", "Model Number", "Model") and value.strip():
            model = value.strip()[:80]
    marks = ("Solid State Device", "NVMe Version", "NVMe Log", "NVM Express")
    solid = any(mark in line for line in lines for mark in marks) or any(
        "Rotation Rate : " in line and "(SSD)" in line for line in lines
    )
    return Report(attributes, _capacity(head), model, solid)
