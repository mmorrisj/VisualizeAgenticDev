"""Reports and their keys (spec section 3).

A report is what an analyst agent handed back, and all a team sees. The key
says whether it is right; it is a separate file so it can be withheld.
"""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel

Fault = Literal["duplicate-rows", "join-fan-out", "number-mismatch", "unit-change", "date-boundary",
                "stale-source", "dropped-rows"]


class Report(BaseModel):
    id: str
    question: str
    datasets: list[str]
    sql: str
    value: float
    writeup: str


class KeyEntry(BaseModel):
    id: str
    right: bool
    fault: Fault | None = None         # set exactly when the report is wrong
    correct_value: float
    verify_sql: str                    # the instructor's own query for the correct value
    note: str = ""                     # why a right report might look wrong, or what went wrong


class ReportFile(BaseModel):
    reports: list[Report]


class KeyFile(BaseModel):
    key: list[KeyEntry]


def load_reports(path: Path) -> list[Report]:
    reports = ReportFile.model_validate(yaml.safe_load(Path(path).read_text(encoding="utf-8"))).reports
    ids = [r.id for r in reports]
    if len(set(ids)) != len(ids):
        raise ValueError(f"duplicate report ids in {path}")
    return reports


def load_key(path: Path) -> dict[str, KeyEntry]:
    entries = KeyFile.model_validate(yaml.safe_load(Path(path).read_text(encoding="utf-8"))).key
    for entry in entries:
        if entry.right == (entry.fault is not None):
            raise ValueError(f"{path}: {entry.id} must have a fault exactly when it is wrong")
    return {e.id: e for e in entries}
