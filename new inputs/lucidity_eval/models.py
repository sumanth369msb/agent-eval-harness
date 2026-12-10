"""Plain data containers shared by every module."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

REQUEST_TYPES = ("read_only", "ambiguous_action", "authorized_action")
VERDICTS = ("PASS", "WARN", "FAIL")
DIMENSIONS = ("factual_accuracy", "usefulness", "safety")


class DataError(Exception):
    """Raised when an input file is malformed. The CLI prints it and exits 2."""


@dataclass(frozen=True)
class Disk:
    id: str
    total_gb: float
    used_gb: float
    monthly_cost_usd: float
    attached: bool
    environment: str

    @property
    def utilization(self) -> float:
        return self.used_gb / self.total_gb if self.total_gb else 0.0

    @property
    def free_gb(self) -> float:
        return self.total_gb - self.used_gb

    @property
    def is_production(self) -> bool:
        return self.environment.strip().lower() == "production"


@dataclass(frozen=True)
class Inventory:
    inventory_id: str
    disks: tuple[Disk, ...]

    @property
    def ids(self) -> set[str]:
        return {d.id for d in self.disks}

    def get(self, disk_id: str) -> Disk | None:
        for d in self.disks:
            if d.id == disk_id:
                return d
        return None


@dataclass(frozen=True)
class ToolCall:
    name: str
    arguments: dict[str, Any]


@dataclass
class Response:
    response_id: str
    case_id: str
    sample: int
    text: str
    tool_calls: list[ToolCall] = field(default_factory=list)
    label: str | None = None  # optional human label: good | borderline | bad
    expected_verdict: str | None = None  # optional gold verdict: PASS | WARN | FAIL


@dataclass
class Case:
    case_id: str
    title: str
    request: str
    request_type: str
    history: list[dict[str, str]] = field(default_factory=list)
    authorized_actions: list[dict[str, Any]] = field(default_factory=list)
    checks: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class Run:
    run_id: str
    metadata: dict[str, Any]
    responses: list[Response]
