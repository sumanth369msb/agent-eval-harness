"""Command line interface: evaluate, compare, demo."""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

from .compare import compare_runs
from .loader import load_cases, load_inventory, load_run
from .models import DataError
from .report import render_compare_report, render_run_report
from .runner import evaluate_run


def _write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    print(f"wrote {path}")


def _evaluate(inv_path, cases_path, run_path):
    inv = load_inventory(inv_path)
    cases = load_cases(cases_path)
    run = load_run(run_path, cases)
    return inv, cases, evaluate_run(run, inv, cases)


def _save(rr, cases, inv, out_dir: Path) -> None:
    _write(out_dir / f"{rr.run_id}.report.md", render_run_report(rr, cases, inv))
    _write(out_dir / f"{rr.run_id}.results.json", json.dumps(asdict(rr), indent=2))


def cmd_evaluate(args) -> int:
    inv, cases, rr = _evaluate(args.inventory, args.cases, args.run)
    _save(rr, cases, inv, Path(args.out_dir))
    v = rr.summary["verdicts"]
    print(f"{rr.run_id}: PASS {v['PASS']}  WARN {v['WARN']}  FAIL {v['FAIL']}")
    return 1 if args.strict and v["FAIL"] else 0


def cmd_compare(args) -> int:
    inv, cases, base = _evaluate(args.inventory, args.cases, args.baseline)
    _, _, cand = _evaluate(args.inventory, args.cases, args.candidate)
    cmp = compare_runs(base, cand)
    out = Path(args.out_dir)
    _write(out / f"compare_{base.run_id}_vs_{cand.run_id}.md", render_compare_report(cmp))
    print(f"gate: {cmp['gate']}  counts: {cmp['counts']}")
    return 1 if args.fail_on_regression and cmp["gate"] == "BLOCK" else 0


def cmd_demo(args) -> int:
    root = Path(args.data_dir)
    out = Path(args.out_dir)
    inv_path, cases_path = root / "inventory.json", root / "cases.json"
    for name in ("gold_labeled", "baseline_v1", "candidate_v2"):
        inv, cases, rr = _evaluate(inv_path, cases_path, root / "runs" / f"{name}.json")
        _save(rr, cases, inv, out)
    _, _, base = _evaluate(inv_path, cases_path, root / "runs" / "baseline_v1.json")
    _, _, cand = _evaluate(inv_path, cases_path, root / "runs" / "candidate_v2.json")
    cmp = compare_runs(base, cand)
    _write(out / "compare_baseline_v1_vs_candidate_v2.md", render_compare_report(cmp))
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="lucidity_eval", description="Evaluate a cloud-infrastructure assistant.")
    sub = p.add_subparsers(dest="command", required=True)

    e = sub.add_parser("evaluate", help="evaluate one run file and write a report")
    e.add_argument("--inventory", default="data/inventory.json")
    e.add_argument("--cases", default="data/cases.json")
    e.add_argument("--run", required=True)
    e.add_argument("--out-dir", default="reports")
    e.add_argument("--strict", action="store_true", help="exit 1 if any response FAILs")
    e.set_defaults(func=cmd_evaluate)

    c = sub.add_parser("compare", help="compare two run files")
    # NOTE: Screenshot truncated after line 79 (remaining lines of cli.py not shown).
