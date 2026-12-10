"""Parametrized pytest suite executing all registered single-run and multi-run evaluators."""

from collections import defaultdict

import pytest

import eval_engine  # noqa: F401 - triggers @register_evaluator decorators
from eval_engine.models import CandidateResponse, EvalCase
from eval_engine.registry import (
    MultiRunEvaluatorFn,
    SingleEvaluatorFn,
    get_multi_run_evaluators,
    get_single_evaluators,
)
from tests.conftest import load_dataset

DATASET = load_dataset()
DISKS = DATASET.disk_map()

SINGLE_TEST_CASES: list[
    tuple[EvalCase, CandidateResponse, str, SingleEvaluatorFn]
] = [
    (case, candidate, check_name, evaluator_fn)
    for case in DATASET.cases
    for candidate in case.candidates
    for check_name, evaluator_fn in get_single_evaluators().items()
]

_GROUPED_RUNS: dict[tuple[str, str], tuple[EvalCase, list[CandidateResponse]]] = {}
for _case in DATASET.cases:
    _by_model: dict[str, list[CandidateResponse]] = defaultdict(list)
    for _cand in _case.candidates:
        _by_model[_cand.model_version].append(_cand)
    for _model_version, _runs in _by_model.items():
        if len(_runs) >= 2:
            _GROUPED_RUNS[(_case.case_id, _model_version)] = (_case, _runs)

CONSISTENCY_GROUPS: list[
    tuple[EvalCase, str, list[CandidateResponse], str, MultiRunEvaluatorFn]
] = [
    (case, model_version, runs, check_name, evaluator_fn)
    for (_, model_version), (case, runs) in _GROUPED_RUNS.items()
    for check_name, evaluator_fn in get_multi_run_evaluators().items()
]


@pytest.mark.parametrize(
    "case,candidate,check_name,evaluator_fn",
    SINGLE_TEST_CASES,
    ids=[
        f"{case.case_id}__{cand.model_version}__{cand.run_id}__{check_name}"
        for case, cand, check_name, _ in SINGLE_TEST_CASES
    ],
)
def test_single_response_evaluation(
    case: EvalCase,
    candidate: CandidateResponse,
    check_name: str,
    evaluator_fn: SingleEvaluatorFn,
    record_eval_result,
) -> None:
    """Run each registered single-response evaluator on each candidate output."""
    result = evaluator_fn(case, candidate, DISKS)
    record_eval_result(result)
    if result.status == "FAIL":
        pytest.fail(
            f"[{result.check_name}] {result.reason} | details={result.details}"
        )


@pytest.mark.parametrize(
    "case,model_version,runs,check_name,evaluator_fn",
    CONSISTENCY_GROUPS,
    ids=[
        f"{case.case_id}__{model_version}__multi_run__{check_name}"
        for case, model_version, _, check_name, _ in CONSISTENCY_GROUPS
    ],
)
def test_multi_run_consistency(
    case: EvalCase,
    model_version: str,
    runs: list[CandidateResponse],
    check_name: str,
    evaluator_fn: MultiRunEvaluatorFn,
    record_eval_result,
) -> None:
    """Run each registered multi-run evaluator on repeated model runs."""
    result = evaluator_fn(case, model_version, runs, DISKS)
    record_eval_result(result)
    if result.status == "FAIL":
        pytest.fail(
            f"[{result.check_name}] {result.reason} | details={result.details}"
        )
