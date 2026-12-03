"""Core contracts shared by the evaluator, demo RAG app, API, and CLI."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class RetrievedContext(StrictModel):
    id: str
    text: str
    score: float = 0.0
    source_id: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class RagResponse(StrictModel):
    answer: str = ""
    contexts: list[RetrievedContext] = Field(default_factory=list)
    sources: list[str] = Field(default_factory=list)
    model_version: str | None = None
    prompt_version: str | None = None
    latency_ms: float | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class QueryRequest(StrictModel):
    question: str = Field(min_length=1)
    top_k: int = Field(default=5, ge=1, le=50)
    model_version: str | None = None
    prompt_version: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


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
    raw: dict[str, Any] = Field(default_factory=dict)


class CaseResult(StrictModel):
    case_id: str
    question: str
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


class GateReport(StrictModel):
    passed: bool
    failures: list[GateFailure] = Field(default_factory=list)
    checked_metrics: list[str] = Field(default_factory=list)


class EvaluationResult(StrictModel):
    result_id: str = Field(default_factory=lambda: str(uuid4()))
    dataset_name: str
    dataset_version: str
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
    cases: list[CaseResult] = Field(default_factory=list)
    passed: bool = True
    gate: GateReport | None = None

    @property
    def failed_cases(self) -> list[CaseResult]:
        return [case for case in self.cases if not case.passed or case.error]


class EvaluationRunSummary(StrictModel):
    id: str
    dataset_name: str
    dataset_version: str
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
