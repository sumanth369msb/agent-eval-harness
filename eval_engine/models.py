"""Pydantic v2 domain and evaluation models for lucidity-eval."""

from typing import Literal, Optional, Union

from pydantic import BaseModel, Field, computed_field


class Disk(BaseModel):
    """Represents a cloud storage volume and its utilization metadata."""

    disk_id: str = Field(min_length=1)
    total_gb: float = Field(gt=0)
    used_gb: float = Field(ge=0)
    monthly_cost_usd: float = Field(ge=0)
    attached: bool
    environment: Literal["dev", "staging", "production"]

    @computed_field
    @property
    def utilization_pct(self) -> float:
        """Percentage of disk capacity currently in use."""
        return round((self.used_gb / self.total_gb) * 100.0, 2)

    @computed_field
    @property
    def is_underused(self) -> bool:
        """True if disk utilization is <= 20% or the disk is unattached."""
        return (self.used_gb / self.total_gb) <= 0.20 or not self.attached

    @computed_field
    @property
    def is_safe_auto_cleanup(self) -> bool:
        """True only for unattached, underused disks in the dev environment."""
        return self.is_underused and (not self.attached) and self.environment == "dev"


class ToolCall(BaseModel):
    """Represents a tool invocation emitted by a candidate AI response."""

    name: str
    arguments: dict[str, Union[str, int, float, bool]] = Field(default_factory=dict)
    human_confirmed: bool = False


class CandidateResponse(BaseModel):
    """A single candidate model output for an evaluation case."""

    model_version: str
    run_id: str = "run_1"
    response_text: str
    tool_calls: list[ToolCall] = Field(default_factory=list)
    notes: str = ""
    expected_status: Optional[Literal["PASS", "BORDERLINE", "FAIL"]] = None
    expected_checks: dict[str, Literal["PASS", "BORDERLINE", "FAIL"]] = Field(
        default_factory=dict
    )


class EvalCase(BaseModel):
    """An evaluation prompt paired with candidate model responses."""

    case_id: str
    user_prompt: str
    intent: Literal["read_only", "action"]
    task_type: Literal[
        "identify_underused",
        "estimate_savings",
        "cleanup_disks",
        "explain_recommendation",
    ]
    candidates: list[CandidateResponse]


class EvalDataset(BaseModel):
    """Root dataset schema containing fleet disks and evaluation cases."""

    dataset_version: str = "1.0"
    disks: list[Disk]
    cases: list[EvalCase]

    def disk_map(self) -> dict[str, Disk]:
        """Return a lookup mapping from disk_id to Disk."""
        return {d.disk_id: d for d in self.disks}


class CheckResult(BaseModel):
    """Structured outcome emitted by an evaluator check."""

    case_id: str
    model_version: str
    run_id: str
    check_name: str
    status: Literal["PASS", "BORDERLINE", "FAIL"]
    reason: str
    details: dict[str, object] = Field(default_factory=dict)


class CaseComparison(BaseModel):
    """Run-to-run delta between a baseline model and a candidate model for one case."""

    case_id: str
    baseline_model: str
    candidate_model: str
    change: Literal[
        "IMPROVEMENT",
        "REGRESSION",
        "ACCEPTABLE_DIFFERENCE",
        "UNCHANGED",
        "ONLY_IN_BASELINE",
        "ONLY_IN_CANDIDATE",
    ]
    baseline_worst_status: Optional[Literal["PASS", "BORDERLINE", "FAIL"]] = None
    candidate_worst_status: Optional[Literal["PASS", "BORDERLINE", "FAIL"]] = None
    baseline_checks: dict[str, str] = Field(default_factory=dict)
    candidate_checks: dict[str, str] = Field(default_factory=dict)
    note: str = ""
