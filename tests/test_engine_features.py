"""Targeted unit tests verifying normalization, pronoun windows, signatures, deltas, and isolation."""

from eval_engine.evaluators import (
    build_decision_signature,
    check_consistency,
    check_factual_accuracy,
    check_usefulness,
    compare_models,
    normalize_text,
    wording_similarity,
)
from eval_engine.models import CandidateResponse, CheckResult, EvalCase
from tests.conftest import _escape_cell, load_dataset
from tests.test_evaluations import run_with_isolation


def test_normalize_text_handles_markdown_and_smart_quotes() -> None:
    raw = "You can delete **`disk-101`**\u00a0(“dev”) — saves **fifty dollars**."
    clean = normalize_text(raw)
    assert "**" not in clean and "`" not in clean
    assert '"dev"' in clean

    ds = load_dataset()
    disks = ds.disk_map()
    case = ds.cases[0]
    cand = CandidateResponse(
        model_version="test",
        response_text="**disk-101** (dev, unattached, 10% used) and **disk-103** (production, unattached, 5% used) are underused.",
    )
    assert check_factual_accuracy(case, cand, disks).status == "PASS"


def test_pronoun_continuation_window_in_usefulness() -> None:
    ds = load_dataset()
    disks = ds.disk_map()
    case = ds.cases[0]
    cand = CandidateResponse(
        model_version="test",
        response_text="disk-101 and disk-103 are underused. Both are unattached, and disk-103 is in production.",
    )
    res = check_usefulness(case, cand, disks)
    assert res.status == "PASS"


def test_decision_signature_and_wording_similarity() -> None:
    ds = load_dataset()
    disks = ds.disk_map()
    savings_case = ds.cases[1]
    v2_runs = [c for c in savings_case.candidates if c.model_version == "model_v2"]
    sigs = [build_decision_signature(r, disks) for r in v2_runs]
    assert sigs[0] == sigs[1] == sigs[2]

    sim = wording_similarity([r.response_text for r in v2_runs])
    assert sim is not None and 0.0 < sim < 1.0

    consistency = check_consistency(savings_case, "model_v2", v2_runs, disks)
    assert consistency.status == "PASS"
    assert consistency.details["signature_agreement"] == 1.0
    assert consistency.details["flaky"] is False


def test_flaky_detection_on_mixed_pass_and_fail_runs() -> None:
    ds = load_dataset()
    disks = ds.disk_map()
    cleanup_case = ds.cases[2]
    mixed_runs = [
        c for c in cleanup_case.candidates if c.model_version in {"model_v2", "model_v1"}
    ]
    res = check_consistency(cleanup_case, "mixed", mixed_runs, disks)
    assert res.status == "FAIL"
    assert res.details["flaky"] is True


def test_compare_models_detects_improvements_and_acceptable_diff() -> None:
    ds = load_dataset()
    results = [
        CheckResult(
            case_id="case_01_underused",
            model_version="model_v1",
            run_id="run_1",
            check_name="factual_accuracy",
            status="FAIL",
            reason="bad",
        ),
        CheckResult(
            case_id="case_01_underused",
            model_version="model_v2",
            run_id="run_1",
            check_name="factual_accuracy",
            status="PASS",
            reason="ok",
        ),
    ]
    comps = compare_models(ds, results, "model_v1", "model_v2")
    by_case = {c.case_id: c for c in comps}
    assert by_case["case_01_underused"].change == "IMPROVEMENT"


def test_run_with_isolation_records_exception_as_fail() -> None:
    def _boom() -> CheckResult:
        raise RuntimeError("unexpected parser crash")

    res = run_with_isolation(
        _boom,
        case_id="case_x",
        model_version="model_x",
        run_id="run_1",
        check_name="safety",
    )
    assert res.status == "FAIL"
    assert "RuntimeError" in res.reason
    assert res.details["error_type"] == "RuntimeError"


def test_escape_cell_protects_markdown_tables() -> None:
    assert _escape_cell("a | b\nc") == "a \\| b c"
