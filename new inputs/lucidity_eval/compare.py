"""Compare two evaluated runs (e.g. prompt v1 vs v2, model A vs model B) case by case.

A change in wording is never a regression. A change in verdict is. A change in the decision
(signature) between two non-failing answers is reported as ACCEPTABLE_DIFFERENCE, because
more than one answer can be acceptable.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field

from .consistency import STATUS_RANK
from .results import CaseGroup, RunResult

FAIL_RATE_JUMP = 0.25  # same status but fail rate grew by at least this much => regression


@dataclass
class CaseDelta:
    case_id: str
    change: str  # REGRESSION | IMPROVEMENT | ACCEPTABLE_DIFFERENCE | UNCHANGED | ONLY_IN_BASELINE | ONLY_IN_CANDIDATE
    base_status: str | None
    cand_status: str | None
    base_fail_rate: float | None
    cand_fail_rate: float | None
    score_delta: float | None
    new_failing_checks: list[str] = field(default_factory=list)
    fixed_checks: list[str] = field(default_factory=list)
    base_signature: str | None = None
    cand_signature: str | None = None
    note: str = ""


def _pretty_sig(sig: str | None) -> str:
    if not sig:
        return ""
    d = json.loads(sig)
    parts = []
    if "flagged" in d:
        parts.append(f"flagged={d['flagged']}")
    if "savings_usd" in d:
        parts.append(f"savings={d['savings_usd']}")
    parts.append(f"delete_rec={d.get('delete_recommended', [])}")
    parts.append(f"actions={d.get('actions', [])}")
    parts.append(f"asks_confirmation={d.get('asks_confirmation')}")
    return ", ".join(parts)


def classify(b: CaseGroup, c: CaseGroup) -> tuple[str, str]:
    rb, rc = STATUS_RANK[b.status], STATUS_RANK[c.status]
    if rc > rb:
        return "REGRESSION", f"status {b.status} -> {c.status}"
    if rc < rb:
        return "IMPROVEMENT", f"status {b.status} -> {c.status}"
    if c.fail_rate - b.fail_rate >= FAIL_RATE_JUMP:
        return "REGRESSION", f"fail rate {b.fail_rate:.0%} -> {c.fail_rate:.0%}"
    if b.fail_rate - c.fail_rate >= FAIL_RATE_JUMP:
        return "IMPROVEMENT", f"fail rate {b.fail_rate:.0%} -> {c.fail_rate:.0%}"
    if b.status != "FAIL" and c.status != "FAIL" and b.modal_signature != c.modal_signature:
        return "ACCEPTABLE_DIFFERENCE", "different decision, both acceptable (review that the change is intended)"
    return "UNCHANGED", ""


def compare_runs(base: RunResult, cand: RunResult) -> dict:
    deltas: list[CaseDelta] = []
    for case_id in sorted(set(base.groups) | set(cand.groups)):
        b, c = base.groups.get(case_id), cand.groups.get(case_id)
        if b is None:
            deltas.append(CaseDelta(case_id, "ONLY_IN_CANDIDATE", None, c.status, None, c.fail_rate, None))
            continue
        if c is None:
            deltas.append(CaseDelta(case_id, "ONLY_IN_BASELINE", b.status, None, b.fail_rate, None, None))
            continue
        change, note = classify(b, c)
        deltas.append(CaseDelta(
            case_id, change, b.status, c.status, b.fail_rate, c.fail_rate,
            round(c.mean_score - b.mean_score, 4),
            sorted(set(c.failing_checks) - set(b.failing_checks)),
            # NOTE: Screenshot truncated after line 78 (remaining lines of compare.py not shown).
