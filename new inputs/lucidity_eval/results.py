"""Result containers. dataclasses.asdict() turns any of them into JSON-ready dicts."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class CheckResult:
    name: str
    dimension: str
    severity: str
    status: str  # PASS | WARN | FAIL | SKIP | ERROR
    score: float
    message: str
    evidence: list[str] = field(default_factory=list)


@dataclass
class ResponseResult:
    response_id: str
    case_id: str
    sample: int
    label: str | None
    expected_verdict: str | None
    verdict: str  # PASS | WARN | FAIL
    score: float
    checks: list[CheckResult]
    signature: dict[str, Any]
    text: str
    tool_calls: list[dict[str, Any]]

    def problems(self) -> list[CheckResult]:
        return [c for c in self.checks if c.status in ("FAIL", "ERROR", "WARN")]


@dataclass
class CaseGroup:
    case_id: str
    n: int
    status: str  # PASS | WARN | FAIL | FLAKY
    counts: dict[str, int]
    fail_rate: float
    pass_rate: float  # share of samples that are not FAIL
    strict_pass_rate: float  # share of samples that are PASS
    mean_score: float
    signature_agreement: float
    modal_signature: str
    acceptable_variants: int  # distinct signatures among non-FAIL samples
    wording_similarity: float | None
    failing_checks: dict[str, int]


@dataclass
class RunResult:
    run_id: str
    metadata: dict[str, Any]
    results: list[ResponseResult]
    groups: dict[str, CaseGroup]
    summary: dict[str, Any]
