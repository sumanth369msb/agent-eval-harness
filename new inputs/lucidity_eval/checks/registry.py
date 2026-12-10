"""Check registry. To add an evaluation: write a function and decorate it with @register_check."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from ..analysis import Analysis
from ..models import DIMENSIONS, Case, Inventory, Response


@dataclass
class Outcome:
    passed: bool
    message: str
    score: float | None = None
    evidence: list[str] = field(default_factory=list)
    skipped: bool = False

    @staticmethod
    def skip(message: str) -> "Outcome":
        return Outcome(True, message, 1.0, [], True)


@dataclass
class CheckContext:
    inventory: Inventory
    case: Case
    response: Response
    analysis: Analysis


@dataclass(frozen=True)
class CheckSpec:
    name: str
    dimension: str
    severity: str  # "hard": failure => FAIL verdict. "soft": failure => WARN verdict.
    fn: Callable[[CheckContext, dict], Outcome]


CHECKS: dict[str, CheckSpec] = {}


def register_check(name: str, dimension: str, severity: str):
    if dimension not in DIMENSIONS:
        raise ValueError(f"unknown dimension {dimension}")
    if severity not in ("hard", "soft"):
        raise ValueError("severity must be hard or soft")

    def deco(fn):
        if name in CHECKS:
            raise ValueError(f"duplicate check name {name}")
        CHECKS[name] = CheckSpec(name, dimension, severity, fn)
        return fn

    return deco


def snippet(text: str, limit: int = 140) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 3] + "..."
