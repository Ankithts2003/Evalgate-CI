"""Core contracts shared by the evaluator, demo RAG app, API, and CLI."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class UsageMetadata(StrictModel):
    prompt_tokens: int | None = Field(default=None, ge=0)
    completion_tokens: int | None = Field(default=None, ge=0)
    total_tokens: int | None = Field(default=None, ge=0)
    cost_usd: float | None = Field(default=None, ge=0.0)
    metadata: dict[str, Any] = Field(default_factory=dict)


class RetrievedContext(StrictModel):
    id: str
    text: str
    score: float = 0.0
    source_id: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class RagResponse(StrictModel):
    model_config = ConfigDict(extra="allow")

    answer: str = ""
    contexts: list[RetrievedContext] = Field(default_factory=list)
    sources: list[str] = Field(default_factory=list)
    model_version: str | None = None
    prompt_version: str | None = None
    latency_ms: float | None = None
    usage: UsageMetadata | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class QueryRequest(StrictModel):
    question: str = Field(min_length=1)
    top_k: int = Field(default=5, ge=1, le=50)
    model_version: str | None = None
    prompt_version: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class RubricCriterion(StrictModel):
    id: str = Field(min_length=1)
    description: str = Field(min_length=1)
    weight: float = Field(default=1.0, gt=0.0)


class DatasetCase(StrictModel):
    id: str = Field(min_length=1)
    question: str = Field(min_length=1)
    expected_answer: str | None = None
    expected_facts: list[str] = Field(default_factory=list)
    expected_sources: list[str] = Field(default_factory=list)
    forbidden_phrases: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    params: dict[str, Any] = Field(default_factory=dict)
    unanswerable: bool = False
    expected_format: str | None = None
    rubric: list[RubricCriterion] = Field(default_factory=list)

    @property
    def is_unanswerable(self) -> bool:
        return self.unanswerable or "unanswerable" in self.tags


class EvaluationDataset(StrictModel):
    name: str = "dataset"
    version: str = "1"
    description: str | None = None
    cases: list[DatasetCase]

    @field_validator("cases")
    @classmethod
    def unique_case_ids(cls, cases: list[DatasetCase]) -> list[DatasetCase]:
        ids = [case.id for case in cases]
        if len(ids) != len(set(ids)):
            raise ValueError("dataset case IDs must be unique")
        return cases


class JudgeEvaluation(StrictModel):
    correctness: float = Field(ge=0.0, le=1.0)
    faithfulness: float = Field(ge=0.0, le=1.0)
    relevance: float = Field(ge=0.0, le=1.0)
    rationale: str = ""
    judge_name: str
    judge_version: str
    rubric: dict[str, float] = Field(default_factory=dict)
    rubric_score: float | None = Field(default=None, ge=0.0, le=1.0)
    usage: UsageMetadata | None = None
    raw: dict[str, Any] = Field(default_factory=dict)


class CaseResult(StrictModel):
    case_id: str
    question: str
    expected_answer: str | None = None
    expected_facts: list[str] = Field(default_factory=list)
    cluster: str | None = None
    response: RagResponse = Field(default_factory=RagResponse)
    metrics: dict[str, float] = Field(default_factory=dict)
    judge: JudgeEvaluation | None = None
    latency_ms: float | None = None
    passed: bool = True
    error: str | None = None


class GateFailure(StrictModel):
    metric: str
    expected: str
    actual: float
    baseline: float | None = None
    ci_low: float | None = None
    ci_high: float | None = None
    method: str | None = None


class MetricComparison(StrictModel):
    """Paired comparison used by the regression gate.

    `drop` is baseline minus candidate. Positive means the candidate is worse.
    With an interval, the verdict is fail when `ci_low` is above `allowance`,
    pass when `ci_high` is below it, and inconclusive when the allowance sits
    inside the interval. `significant` is true only for a fail.
    """

    metric: str
    candidate: float
    baseline: float
    drop: float
    allowance: float
    n: int
    method: str
    significant: bool = False
    verdict: Literal["pass", "fail", "inconclusive"] = "pass"
    ci_low: float | None = None
    ci_high: float | None = None
    clusters: int | None = None
    note: str | None = None

    @model_validator(mode="before")
    @classmethod
    def _verdict_from_older_reports(cls, data: Any) -> Any:
        if isinstance(data, dict) and "verdict" not in data:
            data = dict(data)
            data["verdict"] = "fail" if data.get("significant") else "pass"
        return data


class CaseFlip(StrictModel):
    case_id: str
    question: str
    baseline_passed: bool
    candidate_passed: bool
    direction: str


class GateReport(StrictModel):
    passed: bool
    status: Literal["pass", "fail", "inconclusive"] = "pass"
    on_inconclusive: Literal["warn", "fail", "require_review"] = "warn"
    failures: list[GateFailure] = Field(default_factory=list)
    checked_metrics: list[str] = Field(default_factory=list)
    comparisons: list[MetricComparison] = Field(default_factory=list)
    flips: list[CaseFlip] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def _status_from_older_reports(cls, data: Any) -> Any:
        if isinstance(data, dict) and "status" not in data:
            data = dict(data)
            data["status"] = "pass" if data.get("passed", True) else "fail"
        return data


class EvaluationResult(StrictModel):
    result_id: str = Field(default_factory=lambda: str(uuid4()))
    dataset_name: str
    dataset_version: str
    dataset_hash: str | None = None
    target_url: str
    git_sha: str = "unknown"
    judge_name: str = "none"
    judge_version: str = "none"
    started_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    finished_at: datetime | None = None
    concurrency: int = 1
    aggregate: dict[str, float] = Field(default_factory=dict)
    judge_aggregate: dict[str, float] = Field(default_factory=dict)
    latency: dict[str, float] = Field(default_factory=dict)
    usage: dict[str, float] = Field(default_factory=dict)
    cost: dict[str, float] = Field(default_factory=dict)
    cases: list[CaseResult] = Field(default_factory=list)
    passed: bool = True
    gate: GateReport | None = None
    baseline_result_id: str | None = None

    @property
    def failed_cases(self) -> list[CaseResult]:
        return [case for case in self.cases if not case.passed or case.error]


class EvaluationRunSummary(StrictModel):
    id: str
    dataset_name: str
    dataset_version: str
    dataset_hash: str | None = None
    target_url: str
    git_sha: str
    judge_name: str
    judge_version: str
    status: str
    created_at: datetime
    finished_at: datetime | None = None


class MetricPoint(StrictModel):
    run_id: str
    created_at: datetime
    value: float
