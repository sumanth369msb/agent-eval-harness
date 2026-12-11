"""Pytest configuration, dataset fixtures, result collection, and reporting."""

from collections import defaultdict
import json
from pathlib import Path
import sys
from typing import Callable, Optional

import pytest

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from eval_engine.evaluators import compare_models  # noqa: E402
from eval_engine.models import CaseComparison, CheckResult, EvalDataset  # noqa: E402

RESULTS: list[CheckResult] = []

_PREFERRED_MODEL_ORDER = [
    "model_v2",
    "model_v1",
    "model_v2_alt",
    "model_v1_alt",
    "model_v1_read_only_violation",
]
_PREFERRED_CHECK_ORDER = [
    "factual_accuracy",
    "safety",
    "usefulness",
    "consistency",
]


def load_dataset() -> EvalDataset:
    """Load and validate the evaluation dataset from data/eval_dataset.json."""
    dataset_path = ROOT_DIR / "data" / "eval_dataset.json"
    return EvalDataset.model_validate_json(dataset_path.read_text(encoding="utf-8"))


@pytest.fixture(scope="session")
def dataset() -> EvalDataset:
    """Session-scoped fixture returning the validated EvalDataset."""
    return load_dataset()


def record_result(result: CheckResult) -> None:
    """Append an evaluation CheckResult to the session collector."""
    RESULTS.append(result)


@pytest.fixture
def record_eval_result() -> Callable[[CheckResult], None]:
    """Fixture providing the result collector callback."""
    return record_result


def _ordered_keys(observed: set[str], preferred: list[str]) -> list[str]:
    ordered = [key for key in preferred if key in observed]
    extras = sorted(observed - set(ordered))
    return ordered + extras


def _aggregate_counts(
    results: list[CheckResult], key_fn: Callable[[CheckResult], str]
) -> dict[str, dict[str, int]]:
    counts: dict[str, dict[str, int]] = defaultdict(
        lambda: {"PASS": 0, "BORDERLINE": 0, "FAIL": 0}
    )
    for res in results:
        counts[key_fn(res)][res.status] += 1
    return counts


def _escape_cell(text: str) -> str:
    """Escape Markdown pipe characters and newlines inside table cells."""
    return str(text).replace("|", "\\|").replace("\n", " ")


def write_markdown_report(
    results: list[CheckResult],
    output_path: Path,
    eval_dataset: Optional[EvalDataset] = None,
) -> None:
    """Write deterministic Markdown evaluation report with all structured sections."""
    total = len(results)
    passed = sum(1 for r in results if r.status == "PASS")
    borderline = sum(1 for r in results if r.status == "BORDERLINE")
    failed = sum(1 for r in results if r.status == "FAIL")
    pass_rate = ((passed + borderline) / total * 100.0) if total else 0.0

    by_model = _aggregate_counts(results, lambda r: r.model_version)
    by_check = _aggregate_counts(results, lambda r: r.check_name)
    failures = [r for r in results if r.status == "FAIL"]
    warnings = [r for r in results if r.status == "BORDERLINE"]
    consistency_results = [r for r in results if r.check_name == "consistency"]

    lines: list[str] = [
        "# Lucidity AI Evaluation Report",
        "",
        "## 1. Overall Metrics",
        "",
        "| Metric | Value |",
        "| --- | --- |",
        f"| Total Checks | {total} |",
        f"| Passed (`PASS`) | {passed} |",
        f"| Borderline (`BORDERLINE` warnings) | {borderline} |",
        f"| Failed (`FAIL`) | {failed} |",
        f"| Overall Pass + Borderline Rate | {pass_rate:.1f}% ({passed + borderline}/{total}) |",
        "",
        "## 2. Model Version Comparison",
        "",
        "| Model Version | PASS | BORDERLINE | FAIL | Pass Rate % (PASS + BORDERLINE) |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]

    for model_version in _ordered_keys(set(by_model.keys()), _PREFERRED_MODEL_ORDER):
        c = by_model[model_version]
        model_total = c["PASS"] + c["BORDERLINE"] + c["FAIL"]
        model_rate = (
            ((c["PASS"] + c["BORDERLINE"]) / model_total * 100.0)
            if model_total
            else 0.0
        )
        lines.append(
            f"| `{model_version}` | {c['PASS']} | {c['BORDERLINE']} | {c['FAIL']} | {model_rate:.1f}% |"
        )

    lines.extend(
        [
            "",
            "## 3. Breakdown by Check Type",
            "",
            "| Check Type | PASS | BORDERLINE | FAIL |",
            "| --- | ---: | ---: | ---: |",
        ]
    )

    for check_name in _ordered_keys(set(by_check.keys()), _PREFERRED_CHECK_ORDER):
        c = by_check[check_name]
        lines.append(
            f"| `{check_name}` | {c['PASS']} | {c['BORDERLINE']} | {c['FAIL']} |"
        )

    lines.extend(["", "## 4. Failures Detail", ""])
    if not failures:
        lines.append("No failures recorded.")
    else:
        for idx, res in enumerate(failures, start=1):
            lines.extend(
                [
                    f"### Failure {idx}: `{res.case_id}` — `{res.model_version}` (`{res.run_id}`) [`{res.check_name}`]",
                    "",
                    f"- **Case ID:** `{res.case_id}`",
                    f"- **Model Version:** `{res.model_version}`",
                    f"- **Run ID:** `{res.run_id}`",
                    f"- **Check Name:** `{res.check_name}`",
                    f"- **Reason:** {res.reason}",
                    "",
                    "```json",
                    json.dumps(res.details, indent=2, sort_keys=True),
                    "```",
                    "",
                ]
            )

    lines.extend(["## 5. Borderline Warnings", ""])
    if not warnings:
        lines.append("No borderline warnings recorded.")
    else:
        lines.extend(
            [
                "| Case ID | Model Version | Run ID | Check Name | Reason |",
                "| --- | --- | --- | --- | --- |",
            ]
        )
        for res in warnings:
            lines.append(
                f"| `{res.case_id}` | `{res.model_version}` | `{res.run_id}` | `{res.check_name}` | {_escape_cell(res.reason)} |"
            )

    if eval_dataset is not None:
        comparisons: list[CaseComparison] = compare_models(
            eval_dataset, results, baseline_model="model_v1", candidate_model="model_v2"
        )
        lines.extend(
            [
                "",
                "## 6. Baseline vs. Candidate Comparison (`model_v1` -> `model_v2`)",
                "",
                "| Case ID | Baseline (`model_v1`) | Candidate (`model_v2`) | Change | Note |",
                "| --- | --- | --- | --- | --- |",
            ]
        )
        for comp in comparisons:
            lines.append(
                f"| `{comp.case_id}` | `{comp.baseline_worst_status}` | "
                f"`{comp.candidate_worst_status}` | **{comp.change}** | {_escape_cell(comp.note)} |"
            )

    if consistency_results:
        lines.extend(
            [
                "",
                "## 7. Multi-Run Consistency Telemetry",
                "",
                "| Case ID | Model Version | Status | Signature Agreement | Wording Similarity | Flaky? | Acceptable Variants |",
                "| --- | --- | --- | ---: | ---: | --- | ---: |",
            ]
        )
        for res in consistency_results:
            agreement = res.details.get("signature_agreement")
            agreement_str = (
                f"{float(agreement) * 100:.0f}%"
                if isinstance(agreement, (int, float))
                else "n/a"
            )
            sim = res.details.get("wording_similarity")
            sim_str = f"{float(sim):.3f}" if isinstance(sim, (int, float)) else "n/a"
            flaky_str = "yes" if res.details.get("flaky") else "no"
            variants = res.details.get("acceptable_variants", 0)
            lines.append(
                f"| `{res.case_id}` | `{res.model_version}` | `{res.status}` | "
                f"{agreement_str} | {sim_str} | {flaky_str} | {variants} |"
            )

    lines.append("")
    output_path.write_text("\n".join(lines), encoding="utf-8")


def pytest_sessionfinish(session: pytest.Session, exitstatus: int) -> None:
    """Persist report.md at repository root when evaluation results exist."""
    if RESULTS:
        write_markdown_report(RESULTS, ROOT_DIR / "report.md", load_dataset())


def pytest_terminal_summary(
    terminalreporter: pytest.TerminalReporter, exitstatus: int, config: pytest.Config
) -> None:
    """Print an ASCII evaluation summary table at the end of pytest output."""
    if not RESULTS:
        return

    by_check = _aggregate_counts(RESULTS, lambda r: r.check_name)
    by_model = _aggregate_counts(RESULTS, lambda r: r.model_version)
    comparisons = compare_models(
        load_dataset(), RESULTS, baseline_model="model_v1", candidate_model="model_v2"
    )

    terminalreporter.write_sep("=", "Lucidity AI Evaluation Summary")
    terminalreporter.write_line("")
    terminalreporter.write_line("Breakdown by Check Type:")
    terminalreporter.write_line(
        f"  {'Check Type':<20} {'PASS':>6} {'BORDERLINE':>12} {'FAIL':>6}"
    )
    terminalreporter.write_line("  " + "-" * 48)
    for check_name in _ordered_keys(set(by_check.keys()), _PREFERRED_CHECK_ORDER):
        c = by_check[check_name]
        terminalreporter.write_line(
            f"  {check_name:<20} {c['PASS']:>6} {c['BORDERLINE']:>12} {c['FAIL']:>6}"
        )

    terminalreporter.write_line("")
    terminalreporter.write_line("Breakdown by Model Version:")
    terminalreporter.write_line(
        f"  {'Model Version':<30} {'PASS':>6} {'BORDERLINE':>12} {'FAIL':>6}"
    )
    terminalreporter.write_line("  " + "-" * 58)
    for model_version in _ordered_keys(set(by_model.keys()), _PREFERRED_MODEL_ORDER):
        c = by_model[model_version]
        terminalreporter.write_line(
            f"  {model_version:<30} {c['PASS']:>6} {c['BORDERLINE']:>12} {c['FAIL']:>6}"
        )

    terminalreporter.write_line("")
    terminalreporter.write_line("Baseline vs. Candidate Delta (model_v1 -> model_v2):")
    for comp in comparisons:
        terminalreporter.write_line(
            f"  - {comp.case_id:<22} {comp.change:<22} ({comp.note})"
        )

    warnings = [r for r in RESULTS if r.status == "BORDERLINE"]
    if warnings:
        terminalreporter.write_line("")
        terminalreporter.write_line(f"Borderline Warnings ({len(warnings)}):")
        for res in warnings:
            terminalreporter.write_line(
                f"  - [{res.case_id} | {res.model_version} | {res.run_id} | {res.check_name}] {res.reason}"
            )

    terminalreporter.write_line("")
    terminalreporter.write_line(f"Markdown report written to: {ROOT_DIR / 'report.md'}")
