"""Core evaluation engine package for lucidity-eval."""

from eval_engine import evaluators as _evaluators  # noqa: F401
from eval_engine.models import (
    CandidateResponse,
    CaseComparison,
    CheckResult,
    Disk,
    EvalCase,
    EvalDataset,
    ToolCall,
)
from eval_engine.registry import (
    get_multi_run_evaluators,
    get_single_evaluators,
    register_evaluator,
)

__all__ = [
    "CandidateResponse",
    "CaseComparison",
    "CheckResult",
    "Disk",
    "EvalCase",
    "EvalDataset",
    "ToolCall",
    "get_multi_run_evaluators",
    "get_single_evaluators",
    "register_evaluator",
]
