from __future__ import annotations

import asyncio
import os
import time
from datetime import UTC, datetime
from typing import Any

from evalgate_core.dataset import dataset_hash
from evalgate_core.judge import JudgeProvider
from evalgate_core.metrics import compute_metrics
from evalgate_core.rag_client import RagClient
from evalgate_core.schemas import (
    CaseResult,
    DatasetCase,
    EvaluationDataset,
    EvaluationResult,
    JudgeEvaluation,
)


def _mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def _percentile(values: list[float], percentile: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, round((percentile / 100) * (len(ordered) - 1))))
    return ordered[index]


def _git_sha() -> str:
    return os.environ.get("EVALGATE_GIT_SHA") or os.environ.get("GITHUB_SHA") or "unknown"


def _case_passed(case: DatasetCase, metrics: dict[str, float]) -> bool:
    checks = [
        metrics.get("answer_presence", 0.0) >= 1.0 or case.is_unanswerable,
        metrics.get("forbidden_phrase_score", 1.0) >= 1.0,
        metrics.get("refusal_correctness", 1.0) >= 1.0,
        metrics.get("format_valid", 1.0) >= 1.0,
    ]
    return all(checks)


def _add_usage(target: dict[str, float], usage: Any) -> None:
    if usage is None:
        return
    for key in ("prompt_tokens", "completion_tokens", "total_tokens"):
        value = getattr(usage, key, None)
        if value is not None:
            target[key] = target.get(key, 0.0) + float(value)


def _usage_totals(case_results: list[CaseResult]) -> tuple[dict[str, float], dict[str, float]]:
    target_usage: dict[str, float] = {}
    judge_usage: dict[str, float] = {}
    target_cost = 0.0
    judge_cost = 0.0
    for result in case_results:
        if result.error is not None:
            continue
        _add_usage(target_usage, result.response.usage)
        _add_usage(judge_usage, result.judge.usage if result.judge else None)
        if result.response.usage and result.response.usage.cost_usd is not None:
            target_cost += result.response.usage.cost_usd
        if result.judge and result.judge.usage and result.judge.usage.cost_usd is not None:
            judge_cost += result.judge.usage.cost_usd

    def totals(prefix: str, values: dict[str, float]) -> dict[str, float]:
        return {f"{prefix}_{key}": values.get(key, 0.0) for key in (
            "prompt_tokens",
            "completion_tokens",
            "total_tokens",
        )}

    usage = {
        **totals("target", target_usage),
        **totals("judge", judge_usage),
        "total_prompt_tokens": target_usage.get("prompt_tokens", 0.0) + judge_usage.get("prompt_tokens", 0.0),
        "total_completion_tokens": target_usage.get("completion_tokens", 0.0) + judge_usage.get("completion_tokens", 0.0),
        "total_tokens": target_usage.get("total_tokens", 0.0) + judge_usage.get("total_tokens", 0.0),
    }
    cost = {
        "target_cost_usd": target_cost,
        "judge_cost_usd": judge_cost,
        "total_cost_usd": target_cost + judge_cost,
    }
    return usage, cost


class EvaluationRunner:
    def __init__(
        self,
        *,
        client: RagClient,
        judge: JudgeProvider,
        concurrency: int = 4,
    ):
        self.client = client
        self.judge = judge
        self.concurrency = max(1, concurrency)

    async def _evaluate_case(self, case: DatasetCase, semaphore: asyncio.Semaphore) -> CaseResult:
        async with semaphore:
            started = time.perf_counter()
            try:
                response = await self.client.query(case, params=case.params)
                elapsed_ms = (time.perf_counter() - started) * 1000
                if response.latency_ms is None:
                    response = response.model_copy(update={"latency_ms": elapsed_ms})
            except Exception as exc:  # noqa: BLE001 - preserve per-case failures in reports
                return CaseResult(
                    case_id=case.id,
                    question=case.question,
                    passed=False,
                    error=f"{type(exc).__name__}: {exc}",
                )

            metrics = compute_metrics(case, response)
            judge_eval: JudgeEvaluation | None = None
            try:
                judge_eval = await self.judge.evaluate(case, response)
            except Exception as exc:  # noqa: BLE001 - deterministic metrics remain useful
                metrics["judge_error"] = 1.0
                judge_eval = JudgeEvaluation(
                    correctness=0.0,
                    faithfulness=0.0,
                    relevance=0.0,
                    rationale=f"Judge failed: {type(exc).__name__}: {exc}",
                    judge_name=getattr(self.judge, "name", "unknown"),
                    judge_version=getattr(self.judge, "version", "unknown"),
                )

            if judge_eval is not None and judge_eval.rubric_score is not None:
                metrics["rubric_score"] = judge_eval.rubric_score

            if case.expected_sources:
                cluster = case.expected_sources[0]
            elif case.is_unanswerable:
                cluster = f"unanswerable:{case.id}"
            else:
                cluster = case.id
            return CaseResult(
                case_id=case.id,
                question=case.question,
                expected_answer=case.expected_answer,
                expected_facts=list(case.expected_facts),
                cluster=cluster,
                response=response,
                metrics=metrics,
                judge=judge_eval,
                latency_ms=response.latency_ms or elapsed_ms,
                passed=_case_passed(case, metrics),
            )

    async def run(self, dataset: EvaluationDataset, *, target_url: str) -> EvaluationResult:
        started_at = datetime.now(UTC)
        semaphore = asyncio.Semaphore(self.concurrency)
        case_results = await asyncio.gather(*(self._evaluate_case(case, semaphore) for case in dataset.cases))
        finished_at = datetime.now(UTC)

        successful = [result for result in case_results if result.error is None]
        metric_names = sorted({name for result in successful for name in result.metrics})
        aggregate = {
            name: _mean([result.metrics[name] for result in successful if name in result.metrics])
            for name in metric_names
        }
        judge_names = [result.judge for result in successful if result.judge is not None]
        judge_aggregate = {
            "correctness": _mean([judge.correctness for judge in judge_names]),
            "faithfulness": _mean([judge.faithfulness for judge in judge_names]),
            "relevance": _mean([judge.relevance for judge in judge_names]),
        } if judge_names else {}
        rubric_scores = [judge.rubric_score for judge in judge_names if judge.rubric_score is not None]
        if rubric_scores:
            judge_aggregate["rubric_score"] = _mean(rubric_scores)
        latencies = [result.latency_ms for result in successful if result.latency_ms is not None]
        usage, cost = _usage_totals(case_results)

        return EvaluationResult(
            dataset_name=dataset.name,
            dataset_version=dataset.version,
            dataset_hash=dataset_hash(dataset),
            target_url=target_url,
            git_sha=_git_sha(),
            judge_name=getattr(self.judge, "name", "none"),
            judge_version=getattr(self.judge, "version", "none"),
            started_at=started_at,
            finished_at=finished_at,
            concurrency=self.concurrency,
            aggregate=aggregate,
            judge_aggregate=judge_aggregate,
            latency={
                "mean": _mean(latencies),
                "p50": _percentile(latencies, 50),
                "p95": _percentile(latencies, 95),
                "max": max(latencies) if latencies else 0.0,
            },
            usage=usage,
            cost=cost,
            cases=list(case_results),
        )
