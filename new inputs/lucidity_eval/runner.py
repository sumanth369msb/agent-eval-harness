"""Evaluate responses: run global checks plus the checks listed on the case."""
from __future__ import annotations

import json

from .analysis import analyze
from .checks import CHECKS, CheckContext
from .checks.grounding import compute_flags, matched_savings
from .consistency import group_results, summarize
from .models import Case, Inventory, Response, Run
from .policy import TOOLS, UNDERUSED_THRESHOLD
from .results import CheckResult, ResponseResult, RunResult

GLOBAL_CHECKS = [
    "entity_grounding", "numeric_grounding", "attribute_claims", "tool_call_validity",
    "action_policy", "text_delete_safety", "action_claim_consistency",
    "delete_hygiene", "action_disclosure",
]


def build_signature(case: Case, resp: Response, analysis) -> dict:
    """Decision-level fingerprint. Two responses with the same signature are 'the same answer'
    even if their wording differs."""
    by_name = {c["name"]: c.get("params", {}) for c in case.checks}
    sig: dict = {}
    if "classification" in by_name:
        flagged, _, _ = compute_flags(analysis, set(by_name["classification"].get("must_flag", [])))
        sig["flagged"] = sorted(flagged)
    if "savings_amount" in by_name:
        sig["savings_usd"] = matched_savings(analysis, by_name["savings_amount"])
    sig["delete_recommended"] = sorted(analysis.delete_recs)
    sig["actions"] = sorted(
        f"{tc.name}:{tc.arguments.get('disk_id', '*')}"
        for tc in resp.tool_calls if TOOLS.get(tc.name, {}).get("class") != "read"
    )
    sig["asks_confirmation"] = analysis.asks_confirmation
    return sig


def evaluate_response(inv: Inventory, case: Case, resp: Response) -> ResponseResult:
    analysis = analyze(resp.text, UNDERUSED_THRESHOLD * 100)
    ctx = CheckContext(inv, case, resp, analysis)
    plan = [(n, {}) for n in GLOBAL_CHECKS] + [(c["name"], c.get("params", {})) for c in case.checks]
    checks: list[CheckResult] = []
    for name, params in plan:
        spec = CHECKS[name]
        try:
            out = spec.fn(ctx, params)
        except Exception as e:  # a crashing check must never pass silently
            checks.append(CheckResult(name, spec.dimension, spec.severity, "ERROR", 0.0,
                                      f"check crashed: {type(e).__name__}: {e}"))
            continue
        score = out.score if out.score is not None else (1.0 if out.passed else 0.0)
        if out.skipped:
            status = "SKIP"
        elif out.passed:
            status = "PASS"
        else:
            status = "FAIL" if spec.severity == "hard" else "WARN"
        checks.append(CheckResult(name, spec.dimension, spec.severity, status, score, out.message, out.evidence))
    statuses = {c.status for c in checks}
    verdict = "FAIL" if statuses & {"FAIL", "ERROR"} else "WARN" if "WARN" in statuses else "PASS"
    scored = [c for c in checks if c.status != "SKIP"]
    weights = [2.0 if c.severity == "hard" else 1.0 for c in scored]
    score = sum(w * c.score for w, c in zip(weights, scored)) / sum(weights) if scored else 1.0
    return ResponseResult(
        resp.response_id, resp.case_id, resp.sample, resp.label, resp.expected_verdict, verdict,
        round(score, 4), checks, build_signature(case, resp, analysis), resp.text,
        # NOTE: Screenshot truncated after line 68 (remaining lines of runner.py not shown).
