from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field

from evalgate_core.schemas import (
    CaseFlip,
    CaseResult,
    EvaluationResult,
    GateFailure,
    GateReport,
    MetricComparison,
)
from evalgate_core.statistics import paired_bootstrap_delta


class GateStatistics(BaseModel):
    enabled: bool = True
    resamples: int = Field(default=1000, ge=100, le=10000)
    confidence: float = Field(default=0.95, gt=0.0, lt=1.0)
    seed: int = 0
    clustered: bool = True


class GatePolicy(BaseModel):
    min_scores: dict[str, float] = Field(default_factory=dict)
    max_regression: dict[str, float] = Field(default_factory=dict)
    hard_floors: dict[str, float] = Field(default_factory=dict)
    fail_on_case_errors: bool = True
    require_same_dataset_hash: bool = False
    on_inconclusive: Literal["warn", "fail", "require_review"] = "warn"
    statistics: GateStatistics = Field(default_factory=GateStatistics)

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
    names = set(policy.min_scores) | set(policy.max_regression) | set(policy.hard_floors)
    names.update(result.aggregate)
    names.update(result.judge_aggregate)
    return sorted(names)


def _case_score(case: CaseResult, metric: str) -> float | None:
    if case.error:
        return None
    if metric.startswith("judge_"):
        if case.judge is None:
            return None
        key = metric.removeprefix("judge_")
        if key == "rubric_score":
            value = case.judge.rubric_score
        else:
            value = getattr(case.judge, key, None)
        if isinstance(value, (int, float)):
            return float(value)
        return None
    if metric in case.metrics:
        return float(case.metrics[metric])
    return None


def _paired_scores(
    result: EvaluationResult,
    baseline: EvaluationResult,
    metric: str,
) -> tuple[list[float], list[float], list[str]]:
    baseline_cases = {case.case_id: case for case in baseline.cases}
    baseline_scores: list[float] = []
    candidate_scores: list[float] = []
    clusters: list[str] = []
    for case in result.cases:
        other = baseline_cases.get(case.case_id)
        if other is None:
            continue
        candidate_score = _case_score(case, metric)
        baseline_score = _case_score(other, metric)
        if candidate_score is None or baseline_score is None:
            continue
        baseline_scores.append(baseline_score)
        candidate_scores.append(candidate_score)
        clusters.append(case.cluster or other.cluster or case.case_id)
    return baseline_scores, candidate_scores, clusters


def evaluate_gate(
    result: EvaluationResult,
    *,
    baseline: EvaluationResult | None = None,
    policy: GatePolicy | None = None,
) -> GateReport:
    policy = policy or GatePolicy()
    failures: list[GateFailure] = []
    comparisons: list[MetricComparison] = []
    checked: list[str] = []

    combined = {**result.aggregate, **{f"judge_{k}": v for k, v in result.judge_aggregate.items()}}
    baseline_combined = {}
    if baseline is not None:
        baseline_combined = {
            **baseline.aggregate,
            **{f"judge_{k}": v for k, v in baseline.judge_aggregate.items()},
        }

    if policy.require_same_dataset_hash and baseline is not None:
        hashes_match = (
            result.dataset_hash is not None
            and baseline.dataset_hash is not None
            and result.dataset_hash == baseline.dataset_hash
        )
        if not hashes_match:
            failures.append(
                GateFailure(
                    metric="dataset_hash",
                    expected="baseline dataset_hash match",
                    actual=0.0,
                )
            )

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
                    method="absolute",
                )
            )

        floor = policy.hard_floors.get(metric)
        if floor is not None and value < floor:
            failures.append(
                GateFailure(
                    metric=metric,
                    expected=f"hard floor >= {floor:.4f}",
                    actual=value,
                    baseline=baseline_combined.get(metric),
                    method="hard_floor",
                )
            )

        allowed = policy.max_regression.get(metric)
        baseline_value = baseline_combined.get(metric)
        if allowed is None or baseline is None or baseline_value is None:
            continue
        comparison = _regression_comparison(
            result,
            baseline,
            metric,
            allowance=allowed,
            aggregate_candidate=value,
            aggregate_baseline=baseline_value,
            policy=policy,
        )
        if comparison is None:
            continue
        comparisons.append(comparison)
        if comparison.verdict == "fail":
            failures.append(
                GateFailure(
                    metric=metric,
                    expected=_regression_expected(comparison, policy.statistics.confidence),
                    actual=comparison.drop,
                    baseline=comparison.baseline,
                    ci_low=comparison.ci_low,
                    ci_high=comparison.ci_high,
                    method=comparison.method,
                )
            )

    errored = [case for case in result.cases if case.error]
    if policy.fail_on_case_errors and errored:
        failures.append(
            GateFailure(
                metric="case_errors",
                expected="0 errored cases",
                actual=float(len(errored)),
            )
        )

    if failures:
        status = "fail"
    elif any(item.verdict == "inconclusive" for item in comparisons):
        status = "inconclusive"
    else:
        status = "pass"
    return GateReport(
        passed=status == "pass",
        status=status,
        on_inconclusive=policy.on_inconclusive,
        failures=failures,
        checked_metrics=checked,
        comparisons=comparisons,
        flips=_case_flips(result, baseline),
    )


def gate_blocks_ci(gate: GateReport) -> bool:
    """True when the process should exit non-zero.

    A fail always blocks. An inconclusive result blocks only when the policy
    says `fail`. `warn` and `require_review` leave the job green and keep the
    verdict in the report.
    """

    if gate.status == "fail":
        return True
    return gate.status == "inconclusive" and gate.on_inconclusive == "fail"


def _regression_expected(comparison: MetricComparison, confidence: float) -> str:
    if comparison.method in {"paired_bootstrap", "cluster_bootstrap"} and comparison.ci_low is not None:
        level = f"{confidence * 100:.0f}%"
        return f"{level} CI lower bound of regression <= {comparison.allowance:.4f}"
    return f"regression <= {comparison.allowance:.4f}"


def _regression_comparison(
    result: EvaluationResult,
    baseline: EvaluationResult,
    metric: str,
    *,
    allowance: float,
    aggregate_candidate: float,
    aggregate_baseline: float,
    policy: GatePolicy,
) -> MetricComparison | None:
    stats = policy.statistics
    baseline_scores, candidate_scores, clusters = _paired_scores(result, baseline, metric)
    if stats.enabled and len(candidate_scores) >= 2:
        use_clusters = stats.clustered and len(set(clusters)) < len(clusters)
        drop, low, high = paired_bootstrap_delta(
            baseline_scores,
            candidate_scores,
            resamples=stats.resamples,
            confidence=stats.confidence,
            seed=stats.seed,
            clusters=clusters if use_clusters else None,
        )
        note = _comparison_note(metric, clusters, clustered=use_clusters)
        method = "cluster_bootstrap" if use_clusters else "paired_bootstrap"
        verdict = _regression_verdict(method=method, drop=drop, allowance=allowance, low=low, high=high)
        return MetricComparison(
            metric=metric,
            candidate=sum(candidate_scores) / len(candidate_scores),
            baseline=sum(baseline_scores) / len(baseline_scores),
            drop=drop,
            allowance=allowance,
            n=len(candidate_scores),
            method=method,
            significant=verdict == "fail",
            verdict=verdict,
            ci_low=low,
            ci_high=high,
            clusters=len(set(clusters)) if use_clusters else None,
            note=note,
        )

    drop = aggregate_baseline - aggregate_candidate
    verdict = _regression_verdict(method="point", drop=drop, allowance=allowance, low=None, high=None)
    return MetricComparison(
        metric=metric,
        candidate=aggregate_candidate,
        baseline=aggregate_baseline,
        drop=drop,
        allowance=allowance,
        n=len(candidate_scores),
        method="point",
        significant=verdict == "fail",
        verdict=verdict,
    )


def _regression_verdict(
    *,
    method: str,
    drop: float,
    allowance: float,
    low: float | None,
    high: float | None,
) -> str:
    if method == "point" or low is None or high is None:
        return "fail" if drop > allowance else "pass"
    if low > allowance:
        return "fail"
    if high < allowance:
        return "pass"
    return "inconclusive"


def _comparison_note(metric: str, clusters: list[str], *, clustered: bool) -> str | None:
    parts: list[str] = []
    if metric == "refusal_correctness":
        unanswerable = sum(1 for cluster in clusters if cluster.startswith("unanswerable:"))
        parts.append(
            f"Refusal moves on the unanswerable cases ({unanswerable} paired). "
            "The point estimate and the interval still average every paired case."
        )
    if clustered:
        parts.append(
            f"Resampled {len(set(clusters))} document clusters because cases that share a source are not independent."
        )
    return " ".join(parts) or None


def _case_flips(result: EvaluationResult, baseline: EvaluationResult | None) -> list[CaseFlip]:
    if baseline is None:
        return []
    previous = {case.case_id: case for case in baseline.cases}
    flips: list[CaseFlip] = []
    for case in result.cases:
        other = previous.get(case.case_id)
        if other is None or other.passed == case.passed:
            continue
        flips.append(
            CaseFlip(
                case_id=case.case_id,
                question=case.question,
                baseline_passed=other.passed,
                candidate_passed=case.passed,
                direction="regressed" if other.passed and not case.passed else "recovered",
            )
        )
    return flips


def result_from_json(payload: str | dict) -> EvaluationResult:
    if isinstance(payload, str):
        data = json.loads(payload)
    else:
        data = payload
    if isinstance(data, dict) and "result" in data and isinstance(data["result"], dict):
        data = data["result"]
    return EvaluationResult.model_validate(data)
