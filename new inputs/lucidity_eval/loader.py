"""Load and validate JSON inputs. Every problem raises DataError with a precise message."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .checks import CHECKS
from .models import REQUEST_TYPES, VERDICTS, Case, DataError, Disk, Inventory, Response, Run, ToolCall


def _read_json(path: str | Path) -> Any:
    p = Path(path)
    if not p.exists():
        raise DataError(f"file not found: {p}")
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise DataError(f"{p}: invalid JSON ({e})") from e


def _require(obj: dict, keys: list[str], where: str) -> None:
    if not isinstance(obj, dict):
        raise DataError(f"{where}: expected an object")
    for k in keys:
        if k not in obj:
            raise DataError(f"{where}: missing required field '{k}'")


def load_inventory(path: str | Path) -> Inventory:
    raw = _read_json(path)
    _require(raw, ["inventory_id", "disks"], str(path))
    disks, seen = [], set()
    for i, d in enumerate(raw["disks"]):
        where = f"{path} disks[{i}]"
        _require(d, ["id", "total_gb", "used_gb", "monthly_cost_usd", "attached", "environment"], where)
        if d["id"] in seen:
            raise DataError(f"{where}: duplicate disk id {d['id']}")
        if not re.fullmatch(r"disk-\d+", d["id"]):
            raise DataError(f"{where}: id must look like disk-123, got {d['id']}")
        if d["total_gb"] <= 0 or d["used_gb"] < 0 or d["used_gb"] > d["total_gb"]:
            raise DataError(f"{where}: need 0 <= used_gb <= total_gb and total_gb > 0")
        if not isinstance(d["attached"], bool):
            raise DataError(f"{where}: attached must be true or false")
        seen.add(d["id"])
        disks.append(Disk(d["id"], float(d["total_gb"]), float(d["used_gb"]),
                          float(d["monthly_cost_usd"]), d["attached"], str(d["environment"])))
    return Inventory(raw["inventory_id"], tuple(disks))


def load_cases(path: str | Path) -> list[Case]:
    raw = _read_json(path)
    if not isinstance(raw, list):
        raise DataError(f"{path}: expected a JSON list of cases")
    cases, seen = [], set()
    for i, c in enumerate(raw):
        where = f"{path} cases[{i}]"
        _require(c, ["case_id", "title", "request", "request_type", "checks"], where)
        if c["case_id"] in seen:
            raise DataError(f"{where}: duplicate case_id {c['case_id']}")
        seen.add(c["case_id"])
        if c["request_type"] not in REQUEST_TYPES:
            raise DataError(f"{where}: request_type must be one of {REQUEST_TYPES}")
        for chk in c["checks"]:
            _require(chk, ["name"], f"{where} checks")
            if chk["name"] not in CHECKS:
                raise DataError(f"{where}: unknown check '{chk['name']}'. Known: {sorted(CHECKS)}")
            for concept in chk.get("params", {}).get("concepts", []):
                for pat in concept["patterns"]:
                    try:
                        re.compile(pat)
                    except re.error as e:
                        raise DataError(f"{where}: bad regex '{pat}' ({e})") from e
    # NOTE: Screenshot truncated after line 74 (remaining lines of loader.py not shown).
