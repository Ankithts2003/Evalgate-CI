from __future__ import annotations

import json
from pathlib import Path

import yaml
from pydantic import BaseModel, Field

from evalgate_core.schemas import EvaluationResult, GateFailure, GateReport


class GatePolicy(BaseModel):
    min_scores: dict[str, float] = Field(default_factory=dict)
    max_regression: dict[str, float] = Field(default_factory=dict)
    fail_on_case_errors: bool = True

    @classmethod
    def load(cls, path: str | Path | None) -> GatePolicy:
        if not path:
            return cls()
        policy_path = Path(path)
        if not policy_path.exists():
            return cls()
        payload = yaml.safe_load(policy_path.read_text(encoding="utf-8")) or {}
        return cls.model_validate(payload)


def _metric_names(result: EvaluationResult, policy: GatePolicy) -> list[str]:
    names = set(policy.min_scores) | set(policy.max_regression)
    names.update(result.aggregate)
    names.update(result.judge_aggregate)
    return sorted(names)


def evaluate_gate(
    result: EvaluationResult,
    *,
    baseline: EvaluationResult | None = None,
    policy: GatePolicy | None = None,
) -> GateReport:
    policy = policy or GatePolicy()
    failures: list[GateFailure] = []
    checked: list[str] = []

    combined = {**result.aggregate, **{f"judge_{k}": v for k, v in result.judge_aggregate.items()}}
    baseline_combined = {}
    if baseline is not None:
        baseline_combined = {
            **baseline.aggregate,
            **{f"judge_{k}": v for k, v in baseline.judge_aggregate.items()},
        }

    for metric in _metric_names(result, policy):
        value = combined.get(metric)
        if value is None:
            continue
        checked.append(metric)

        minimum = policy.min_scores.get(metric)
        if minimum is not None and value < minimum:
            failures.append(
                GateFailure(
                    metric=metric,
                    expected=f">= {minimum:.4f}",
                    actual=value,
                    baseline=baseline_combined.get(metric),
                )
            )

        allowed = policy.max_regression.get(metric)
        baseline_value = baseline_combined.get(metric)
        if allowed is not None and baseline_value is not None:
            regression = baseline_value - value
            if regression > allowed:
                failures.append(
                    GateFailure(
                        metric=metric,
                        expected=f"regression <= {allowed:.4f}",
                        actual=regression,
                        baseline=baseline_value,
                    )
                )

    if policy.fail_on_case_errors and result.failed_cases:
        failures.append(
            GateFailure(
                metric="case_errors",
                expected="0 failed cases",
                actual=float(len(result.failed_cases)),
            )
        )

    return GateReport(passed=not failures, failures=failures, checked_metrics=checked)


def result_from_json(payload: str | dict) -> EvaluationResult:
    if isinstance(payload, str):
        data = json.loads(payload)
    else:
        data = payload
    if isinstance(data, dict) and "result" in data and isinstance(data["result"], dict):
        data = data["result"]
    return EvaluationResult.model_validate(data)
