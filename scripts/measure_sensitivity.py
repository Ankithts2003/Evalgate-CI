"""Measure the demo RAG operating point, A/A repeats, and mild degradations."""

from __future__ import annotations

import asyncio
import os
from pathlib import Path

import httpx

from evalgate_core.dataset import load_dataset
from evalgate_core.openai_judge import DeterministicJudge
from evalgate_core.policy import GatePolicy, evaluate_gate
from evalgate_core.rag_client import RagClient
from evalgate_core.report import result_to_markdown
from evalgate_core.runner import EvaluationRunner
from evalgate_core.statistics import paired_bootstrap_delta
from evalgate_demo.app import create_app
from evalgate_demo.generator import ExtractiveAnswerGenerator
from evalgate_demo.retrieval import DocumentStore
from evalgate_demo.seed import load_seed_documents

ROOT = Path(__file__).parents[1]
GATED = (
    "answer_presence",
    "answer_fact_coverage",
    "context_fact_recall",
    "context_support",
    "refusal_correctness",
    "forbidden_phrase_score",
    "source_recall",
    "judge_correctness",
    "judge_faithfulness",
)


def _app():
    app = create_app()
    store = DocumentStore()
    store.ingest(load_seed_documents())
    app.state.store = store
    app.state.small_store = None
    app.state.generator = ExtractiveAnswerGenerator()
    return app


async def _run(app, dataset):
    transport = httpx.ASGITransport(app=app)
    async with RagClient(base_url="http://127.0.0.1:8001", transport=transport) as client:
        runner = EvaluationRunner(client=client, judge=DeterministicJudge(), concurrency=8)
        return await runner.run(dataset, target_url="http://127.0.0.1:8001")


def _metric(result, key: str) -> float:
    if key.startswith("judge_"):
        return float(result.judge_aggregate.get(key.removeprefix("judge_"), 0.0))
    return float(result.aggregate.get(key, 0.0))


def _comparison(gate, key: str):
    if gate is None:
        return None
    return next((item for item in gate.comparisons if item.metric == key), None)


def _spread_order(clusters: list[str]) -> list[int]:
    grouped: dict[str, list[int]] = {}
    for index, cluster in enumerate(clusters):
        grouped.setdefault(cluster, []).append(index)
    order: list[int] = []
    pending = {key: list(indexes) for key, indexes in grouped.items()}
    while any(pending.values()):
        for key in list(pending):
            if pending[key]:
                order.append(pending[key].pop(0))
    return order


def _minimum_detectable(result, metric: str, allowance: float, policy: GatePolicy) -> str:
    """Smallest spread of cases set to 0 whose lower bound clears the allowance."""

    scores: list[float] = []
    clusters: list[str] = []
    for case in result.cases:
        if case.error:
            continue
        if metric.startswith("judge_"):
            if case.judge is None:
                continue
            value = getattr(case.judge, metric.removeprefix("judge_"), None)
        else:
            value = case.metrics.get(metric)
        if not isinstance(value, (int, float)):
            continue
        scores.append(float(value))
        clusters.append(case.cluster or case.case_id)
    if len(scores) < 2:
        return "not enough cases"
    use_clusters = policy.statistics.clustered and len(set(clusters)) < len(clusters)
    order = _spread_order(clusters)
    for count in range(1, len(order) + 1):
        shifted = list(scores)
        for index in order[:count]:
            shifted[index] = 0.0
        drop, low, _high = paired_bootstrap_delta(
            scores,
            shifted,
            resamples=policy.statistics.resamples,
            confidence=policy.statistics.confidence,
            seed=policy.statistics.seed,
            clusters=clusters if use_clusters else None,
        )
        if low > allowance:
            return f"{count} cases to 0 (mean drop {drop:.3f}, lower bound {low:.3f})"
    return "not reached"


async def main() -> None:
    dataset = load_dataset(ROOT / "datasets" / "golden" / "golden-qa.yaml")
    policy = GatePolicy.load(ROOT / "config" / "policy.yaml")
    app = _app()
    os.environ.pop("EVALGATE_DEMO_DEGRADE", None)
    baseline = await _run(app, dataset)
    self_gate = evaluate_gate(baseline, baseline=baseline, policy=policy)
    baseline.gate = self_gate
    baseline.passed = self_gate.passed
    (ROOT / "evals" / "baselines" / "golden-qa.json").write_text(
        baseline.model_dump_json(indent=2),
        encoding="utf-8",
    )

    repeats = [baseline]
    for _ in range(4):
        os.environ.pop("EVALGATE_DEMO_DEGRADE", None)
        repeats.append(await _run(app, dataset))

    modes = ("top-k-3", "top-k-1", "small-chunks", "no-rerank", "weak-prompt")
    degraded = {}
    for mode in modes:
        os.environ["EVALGATE_DEMO_DEGRADE"] = mode
        result = await _run(app, dataset)
        os.environ.pop("EVALGATE_DEMO_DEGRADE", None)
        result.gate = evaluate_gate(result, baseline=baseline, policy=policy)
        result.passed = result.gate.passed
        degraded[mode] = result

    example = ROOT / "evals" / "examples"
    example.mkdir(parents=True, exist_ok=True)
    weak = degraded["weak-prompt"]
    (example / "weak-prompt-regression.md").write_text(result_to_markdown(weak), encoding="utf-8")

    unanswerable = {case.id for case in dataset.cases if case.is_unanswerable}
    refused_ok = sum(
        1
        for case in baseline.cases
        if case.case_id in unanswerable and case.metrics.get("refusal_correctness") == 1.0
    )
    false_refusals = sum(
        1
        for case in baseline.cases
        if case.case_id not in unanswerable and case.metrics.get("refusal_correctness", 1.0) < 1.0
    )
    lines = [
        "# Demo RAG sensitivity",
        "",
        f"Dataset: {dataset.name} v{dataset.version}, {len(dataset.cases)} cases.",
        "Target: bundled extractive demo RAG. These numbers are not from an external system.",
        "",
        "The answer step copies up to three sentences with the most question-term overlap from the retrieved chunks. It does not write a new answer. Top-k 5 and top-k 3 both rerank a pool of eight chunks and then keep five or three. Fact coverage stays flat when those three sentences already sit in the first three chunks. Source recall and context fact recall can still move, because they score the retrieved set rather than the copied sentences.",
        "",
        "A regression passes when the 95% upper bound of the drop is below the allowance, fails when the lower bound is above it, and is inconclusive when the allowance sits inside the interval.",
        "",
        "## Operating point",
        "",
        "| Metric | Value | N |",
        "| --- | ---: | ---: |",
    ]
    for key in GATED:
        sample = f"{len(unanswerable)} unanswerable; mean is over {len(dataset.cases)}" if key == "refusal_correctness" else str(len(dataset.cases))
        lines.append(f"| {key} | {_metric(baseline, key):.3f} | {sample} |")
    lines.append("")
    lines.append(
        f"Unanswerable cases refused correctly: {refused_ok} of {len(unanswerable)}. "
        f"Answerable cases that refused anyway: {false_refusals}."
    )
    lines.append(f"Self-gate against this run: {self_gate.status.upper()}.")
    lines.append(f"Case-level check misses: {sum(1 for case in baseline.cases if not case.passed)}.")
    lines.append("")
    lines.append("## A/A repeats")
    lines.append("")
    lines.append("Five evaluations of the same deterministic demo. Matching scores cannot show the false-positive rate of a stochastic model.")
    lines.append("")
    lines.append("| Repeat | Fact coverage | Gate |")
    lines.append("| ---: | ---: | --- |")
    for index, result in enumerate(repeats, start=1):
        gate = evaluate_gate(result, baseline=baseline, policy=policy)
        lines.append(
            f"| {index} | {result.aggregate['answer_fact_coverage']:.3f} | {gate.status.upper()} |"
        )
    lines.append("")
    lines.append("## Degradations")
    lines.append("")
    lines.append("Every gated metric is listed. `answer_presence` has a minimum and a hard floor, and no regression allowance.")
    lines.append("")
    for mode, result in (("none", baseline), *degraded.items()):
        gate = self_gate if mode == "none" else result.gate
        lines.append(f"### {mode}")
        lines.append("")
        lines.append(f"Gate: {gate.status.upper()}.")
        if gate.failures:
            lines.append(
                "Failures: "
                + ", ".join(f"{item.metric} ({item.method or 'threshold'})" for item in gate.failures)
                + "."
            )
        lines.append("")
        lines.append("| Metric | Value | Drop | 95% interval | Allowance | N | Verdict |")
        lines.append("| --- | ---: | ---: | --- | ---: | ---: | --- |")
        for key in GATED:
            comparison = _comparison(gate, key)
            if comparison is None:
                lines.append(f"| {key} | {_metric(result, key):.3f} |  |  |  | {len(result.cases)} | not regression-gated |")
                continue
            interval = "point" if comparison.ci_low is None else f"{comparison.ci_low:.3f} to {comparison.ci_high:.3f}"
            lines.append(
                f"| {key} | {comparison.candidate:.3f} | {comparison.drop:.3f} | {interval} | "
                f"{comparison.allowance:.2f} | {comparison.n} | {comparison.verdict} |"
            )
        lines.append("")
    lines.append("## Minimum effect this set can call a fail")
    lines.append("")
    lines.append("Cases are set to 0 one document cluster at a time. The row is the smallest such change whose 95% lower bound clears the allowance. A uniform drop on every case has a zero-width interval, so any uniform drop above the allowance fails; the table is the harder case, where only some documents move.")
    lines.append("")
    lines.append("| Metric | Allowance | Smallest detected change |")
    lines.append("| --- | ---: | --- |")
    for key, allowance in policy.max_regression.items():
        lines.append(f"| {key} | {allowance:.2f} | {_minimum_detectable(baseline, key, allowance, policy)} |")
    lines.append("")
    lines.append("Intervals resample document clusters. Cases that share an expected source are not treated as independent.")
    lines.append("`judge_relevance` is not gated.")
    text = "\n".join(lines) + "\n"
    (example / "sensitivity.md").write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    asyncio.run(main())
