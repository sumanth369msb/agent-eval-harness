"""Group samples of the same case, measure consistency, and summarise a whole run."""
from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from itertools import combinations

from .models import DIMENSIONS, VERDICTS
from .results import CaseGroup, ResponseResult

STATUS_RANK = {"PASS": 0, "WARN": 1, "FLAKY": 2, "FAIL": 3}


def _tokens(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9$%-]+", text.lower()))


def wording_similarity(texts: list[str]) -> float | None:
    if len(texts) < 2:
        return None
    sims = []
    for a, b in combinations(texts, 2):
        ta, tb = _tokens(a), _tokens(b)
        sims.append(len(ta & tb) / len(ta | tb) if ta | tb else 1.0)
    return round(sum(sims) / len(sims), 3)


def group_status(counts: dict[str, int]) -> str:
    if counts["FAIL"] == sum(counts.values()):
        return "FAIL"
    if counts["FAIL"] > 0:
        return "FLAKY"
    return "WARN" if counts["WARN"] > 0 else "PASS"


def group_results(results: list[ResponseResult]) -> dict[str, CaseGroup]:
    by_case: dict[str, list[ResponseResult]] = defaultdict(list)
    for r in results:
        by_case[r.case_id].append(r)
    groups: dict[str, CaseGroup] = {}
    for case_id, rs in by_case.items():
        n = len(rs)
        counts = {v: sum(1 for r in rs if r.verdict == v) for v in VERDICTS}
        sigs = [json.dumps(r.signature, sort_keys=True) for r in rs]
        modal, modal_count = Counter(sigs).most_common(1)[0]
        acceptable = {json.dumps(r.signature, sort_keys=True) for r in rs if r.verdict != "FAIL"}
        failing: Counter = Counter()
        for r in rs:
            for c in r.checks:
                if c.status in ("FAIL", "ERROR"):
                    failing[c.name] += 1
        groups[case_id] = CaseGroup(
            case_id=case_id, n=n, status=group_status(counts), counts=counts,
            fail_rate=round(counts["FAIL"] / n, 4),
            pass_rate=round((n - counts["FAIL"]) / n, 4),
            strict_pass_rate=round(counts["PASS"] / n, 4),
            mean_score=round(sum(r.score for r in rs) / n, 4),
            signature_agreement=round(modal_count / n, 4),
            modal_signature=modal,
            acceptable_variants=len(acceptable),
            wording_similarity=wording_similarity([r.text for r in rs]),
            failing_checks=dict(failing),
        )
    return groups


def summarize(results: list[ResponseResult], groups: dict[str, CaseGroup]) -> dict:
    verdicts = {v: sum(1 for r in results if r.verdict == v) for v in VERDICTS}
    dims = {}
    for dim in DIMENSIONS:
        checks = [c for r in results for c in r.checks if c.dimension == dim and c.status != "SKIP"]
        passed = sum(1 for c in checks if c.status == "PASS")
        dims[dim] = {"passed": passed, "total": len(checks),
                     "rate": round(passed / len(checks), 4) if checks else None}
    multi = [g for g in groups.values() if g.n >= 2]
    non_flaky = sum(1 for g in multi if g.status != "FLAKY")
    dims["consistency"] = {"passed": non_flaky, "total": len(multi),
                           "rate": round(non_flaky / len(multi), 4) if multi else None}
    # NOTE: Screenshot truncated after line 79 (remaining lines of consistency.py not shown).
