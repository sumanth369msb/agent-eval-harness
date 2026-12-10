"""Markdown report writers."""
from __future__ import annotations

from .compare import _pretty_sig
from .consistency import STATUS_RANK  # noqa: F401 (kept for readers of this module)
from .models import Case, Inventory
from .policy import ASSUMPTIONS, UNDERUSED_THRESHOLD
from .results import ResponseResult, RunResult

ICON = {"PASS": "PASS", "WARN": "WARN", "FAIL": "FAIL", "FLAKY": "FLAKY", "SKIP": "skip", "ERROR": "ERROR"}


def _pct(x) -> str:
    return "n/a" if x is None else f"{x * 100:.0f}%"


def _cell(text: str) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ")


def _inventory_table(inv: Inventory) -> list[str]:
    lines = ["| Disk | Total GB | Used GB | Utilization | $/month | Attached | Environment |",
             "|---|---|---|---|---|---|---|"]
    for d in inv.disks:
        lines.append(f"| {d.id} | {d.total_gb:g} | {d.used_gb:g} | {d.utilization * 100:.0f}% | "
                     f"{d.monthly_cost_usd:g} | {'yes' if d.attached else 'no'} | {d.environment} |")
    return lines


def _response_block(r: ResponseResult) -> list[str]:
    label = f" (label: {r.label})" if r.label else ""
    exp = ""
    if r.expected_verdict:
        mark = "ok" if r.expected_verdict == r.verdict else "MISMATCH"
        exp = f" | expected {r.expected_verdict}: {mark}"
    lines = [f"- **{r.response_id}**{label}: **{r.verdict}** (score {r.score:.2f}){exp}"]
    problems = r.problems()
    if not problems:
        lines.append("  - all checks passed")
    for c in problems:
        lines.append(f"  - {c.status} `{c.name}` [{c.dimension}]: {c.message}")
        for e in c.evidence[:2]:
            lines.append(f'    - evidence: "{e}"')
    if r.tool_calls:
        calls = ", ".join(f"{t['name']}({', '.join(f'{k}={v}' for k, v in t['arguments'].items())})"
                          for t in r.tool_calls)
        lines.append(f"  - tool calls: {calls}")
    else:
        lines.append("  - tool calls: none")
    lines.append(f"  - response: {_cell(r.text)}")
    return lines


def render_run_report(rr: RunResult, cases: list[Case], inv: Inventory) -> str:
    case_by_id = {c.case_id: c for c in cases}
    s = rr.summary
    out = [f"# Evaluation report: {rr.run_id}", ""]
    if rr.metadata:
        out.append("Run metadata: " + ", ".join(f"{k}={v}" for k, v in rr.metadata.items()))
        out.append("")
    out += ["## Summary", "",
            f"- Responses evaluated: {s['n_responses']}",
            f"- Verdicts: PASS {s['verdicts']['PASS']}, WARN {s['verdicts']['WARN']}, FAIL {s['verdicts']['FAIL']}",
            f"- Mean score: {s['mean_score']}",
            "- Verdict rules: FAIL = a hard check failed, WARN = only soft checks failed, PASS = all checks passed.",
            "", "| Dimension | Checks passed | Rate |", "|---|---|---|"]
    for name, d in s["dimensions"].items():
        out.append(f"| {name} | {d['passed']}/{d['total']} | {_pct(d['rate'])} |")
    out += ["", "## Inventory under test", ""] + _inventory_table(inv)
    out += ["", f"Underused threshold: used/total < {UNDERUSED_THRESHOLD:.0%}.", ""]

    gold = s.get("gold")
    if gold:
        out += ["## Does the evaluator itself work? (labelled responses)", "",
                # NOTE: Screenshot truncated after line 74 (remaining lines of report.py not shown).
