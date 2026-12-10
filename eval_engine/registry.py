"""Decorator-based evaluator registry for single-run and multi-run checks."""

from typing import Callable, Literal

from eval_engine.models import CandidateResponse, CheckResult, Disk, EvalCase

SingleEvaluatorFn = Callable[[EvalCase, CandidateResponse, dict[str, Disk]], CheckResult]
MultiRunEvaluatorFn = Callable[
    [EvalCase, str, list[CandidateResponse], dict[str, Disk]], CheckResult
]

_SINGLE_EVALUATORS: dict[str, SingleEvaluatorFn] = {}
_MULTI_RUN_EVALUATORS: dict[str, MultiRunEvaluatorFn] = {}


def register_evaluator(
    name: str,
    scope: Literal["single", "multi_run"] = "single",
) -> Callable[[Callable], Callable]:
    """Register an evaluator function under the specified scope."""

    def decorator(fn: Callable) -> Callable:
        if scope == "single":
            if name in _SINGLE_EVALUATORS:
                raise ValueError(
                    f"Evaluator '{name}' is already registered in scope 'single'."
                )
            _SINGLE_EVALUATORS[name] = fn
        elif scope == "multi_run":
            if name in _MULTI_RUN_EVALUATORS:
                raise ValueError(
                    f"Evaluator '{name}' is already registered in scope 'multi_run'."
                )
            _MULTI_RUN_EVALUATORS[name] = fn
        else:
            raise ValueError(f"Unsupported evaluator scope: {scope!r}")
        return fn

    return decorator


def get_single_evaluators() -> dict[str, SingleEvaluatorFn]:
    """Return a shallow copy of registered single-response evaluators."""
    return dict(_SINGLE_EVALUATORS)


def get_multi_run_evaluators() -> dict[str, MultiRunEvaluatorFn]:
    """Return a shallow copy of registered multi-run evaluators."""
    return dict(_MULTI_RUN_EVALUATORS)
