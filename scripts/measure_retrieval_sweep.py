"""Retrieval-only chunk-size × top-k sweep (no generator / no LLM).

Reports source_recall and context_fact_recall with bootstrap mean CIs.
Compares each cell to the reference cell (512-token chunks, top-k 5) using
paired bootstrap on the drop. Do not declare a winner unless intervals separate.
"""

from __future__ import annotations

import argparse
import math
import random
from pathlib import Path

from evalgate_core.dataset import load_dataset
from evalgate_core.metrics import compute_metrics
from evalgate_core.schemas import DatasetCase, RagResponse
from evalgate_core.statistics import paired_bootstrap_delta
from evalgate_demo.retrieval import DocumentStore
from evalgate_demo.seed import load_seed_documents

ROOT = Path(__file__).parents[1]

# ~4 characters per token for English prose; matches common rough packing.
TOKEN_TO_CHARS = 4
CHUNK_TOKENS = (256, 512, 1024)
TOP_KS = (3, 5, 8)
REFERENCE = (512, 5)


def _mean_bootstrap(
    scores: list[float],
    *,
    clusters: list[str],
    resamples: int = 1000,
    confidence: float = 0.95,
    seed: int = 0,
) -> tuple[float, float, float]:
    if not scores:
        return 0.0, 0.0, 0.0
    point = sum(scores) / len(scores)
    if len(scores) == 1 or resamples < 1:
        return point, point, point
    rng = random.Random(seed)
    groups: dict[str, list[float]] = {}
    for cluster, score in zip(clusters, scores, strict=True):
        groups.setdefault(cluster, []).append(score)
    keys = list(groups)
    means: list[float] = []
    for _ in range(resamples):
        if len(keys) == len(scores):
            total = sum(scores[rng.randrange(len(scores))] for _ in range(len(scores)))
            means.append(total / len(scores))
        else:
            chosen = [keys[rng.randrange(len(keys))] for _ in range(len(keys))]
            sample = [value for key in chosen for value in groups[key]]
            means.append(sum(sample) / len(sample))
    means.sort()
    alpha = 1.0 - confidence
    low_index = min(resamples - 1, max(0, math.floor((alpha / 2) * resamples)))
    high_index = min(resamples - 1, max(0, math.ceil((1.0 - alpha / 2) * resamples) - 1))
    return point, means[low_index], means[high_index]


def _retrieval_scores(
    store: DocumentStore,
    cases: list[DatasetCase],
    *,
    top_k: int,
) -> dict[str, tuple[list[float], list[str]]]:
    source_scores: list[float] = []
    fact_scores: list[float] = []
    clusters: list[str] = []
    for case in cases:
        contexts = store.search(case.question, top_k=top_k, rerank=True)
        sources = sorted(
            {
                context.source_id or context.id.split("#", 1)[0]
                for context in contexts
                if context.source_id or context.id
            }
        )
        response = RagResponse(answer="", contexts=contexts, sources=sources)
        metrics = compute_metrics(case, response)
        source_scores.append(float(metrics.get("source_recall", 0.0)))
        fact_scores.append(float(metrics.get("context_fact_recall", 0.0)))
        if case.expected_sources:
            clusters.append(case.expected_sources[0])
        elif case.is_unanswerable:
            clusters.append(f"unanswerable:{case.id}")
        else:
            clusters.append(case.id)
    return {
        "source_recall": (source_scores, clusters),
        "context_fact_recall": (fact_scores, list(clusters)),
    }


def _fmt_ci(point: float, low: float, high: float) -> str:
    return f"{point:.3f} [{low:.3f}, {high:.3f}]"


def _verdict(drop: float, low: float, high: float, *, eps: float = 1e-9) -> str:
    # Intervals "separate" from zero when 0 is outside the CI.
    if low > eps:
        return "worse"
    if high < -eps:
        return "better"
    return "inconclusive"


def run(*, resamples: int, seed: int) -> str:
    dataset = load_dataset(ROOT / "datasets" / "golden" / "golden-qa.yaml")
    documents = load_seed_documents()
    cells: dict[tuple[int, int], dict[str, tuple[list[float], list[str]]]] = {}

    for chunk_tokens in CHUNK_TOKENS:
        store = DocumentStore()
        store.ingest(documents, max_chars=chunk_tokens * TOKEN_TO_CHARS)
        for top_k in TOP_KS:
            cells[(chunk_tokens, top_k)] = _retrieval_scores(store, list(dataset.cases), top_k=top_k)

    ref = cells[REFERENCE]
    lines: list[str] = [
        "# Retrieval sweep (demo corpus)",
        "",
        "Retrieval only: BM25 + rerank, no answer generator, no LLM.",
        f"Dataset: `{dataset.name}` v{dataset.version} ({len(dataset.cases)} cases).",
        f"Chunk sizes approximate tokens as `{TOKEN_TO_CHARS}` characters each.",
        f"Reference cell: **{REFERENCE[0]}-token chunks, top-k {REFERENCE[1]}**.",
        "Mean CIs use cluster bootstrap over document clusters.",
        "Deltas are reference minus cell (positive = this cell is worse than reference).",
        "Do not claim a winner when the verdict is inconclusive.",
        "",
        "## Absolute scores",
        "",
        "| Chunk tokens | top-k | source_recall mean [CI] | context_fact_recall mean [CI] |",
        "| ---: | ---: | --- | --- |",
    ]

    for chunk_tokens in CHUNK_TOKENS:
        for top_k in TOP_KS:
            cell = cells[(chunk_tokens, top_k)]
            src_point, src_low, src_high = _mean_bootstrap(
                cell["source_recall"][0],
                clusters=cell["source_recall"][1],
                resamples=resamples,
                seed=seed,
            )
            fact_point, fact_low, fact_high = _mean_bootstrap(
                cell["context_fact_recall"][0],
                clusters=cell["context_fact_recall"][1],
                resamples=resamples,
                seed=seed + 1,
            )
            marker = " *(ref)*" if (chunk_tokens, top_k) == REFERENCE else ""
            lines.append(
                f"| {chunk_tokens} | {top_k} | {_fmt_ci(src_point, src_low, src_high)}{marker} "
                f"| {_fmt_ci(fact_point, fact_low, fact_high)} |"
            )

    lines.extend(
        [
            "",
            "## Paired drop vs reference (512 / top-k 5)",
            "",
            "| Chunk tokens | top-k | source_recall drop [CI] | verdict | context_fact_recall drop [CI] | verdict |",
            "| ---: | ---: | --- | --- | --- | --- |",
        ]
    )

    for chunk_tokens in CHUNK_TOKENS:
        for top_k in TOP_KS:
            if (chunk_tokens, top_k) == REFERENCE:
                lines.append(f"| {chunk_tokens} | {top_k} | — | ref | — | ref |")
                continue
            cell = cells[(chunk_tokens, top_k)]
            src_drop, src_low, src_high = paired_bootstrap_delta(
                ref["source_recall"][0],
                cell["source_recall"][0],
                resamples=resamples,
                seed=seed + 2,
                clusters=ref["source_recall"][1],
            )
            fact_drop, fact_low, fact_high = paired_bootstrap_delta(
                ref["context_fact_recall"][0],
                cell["context_fact_recall"][0],
                resamples=resamples,
                seed=seed + 3,
                clusters=ref["context_fact_recall"][1],
            )
            lines.append(
                f"| {chunk_tokens} | {top_k} | {_fmt_ci(src_drop, src_low, src_high)} "
                f"| {_verdict(src_drop, src_low, src_high)} "
                f"| {_fmt_ci(fact_drop, fact_low, fact_high)} "
                f"| {_verdict(fact_drop, fact_low, fact_high)} |"
            )

    lines.extend(
        [
            "",
            "## Notes",
            "",
            "- This table is for the **bundled demo corpus**, not a public-docs RAG.",
            "- Generation sweeps should run only on the 2–3 best retrieval cells at temperature 0.",
            "- On short policy docs, large chunks often equal whole documents, so some cells may tie.",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--resamples", type=int, default=1000)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument(
        "--output",
        default=str(ROOT / "evals" / "examples" / "retrieval-sweep.md"),
    )
    args = parser.parse_args()
    report = run(resamples=args.resamples, seed=args.seed)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(report, encoding="utf-8")
    print(report)
    print(f"Wrote {output}")


if __name__ == "__main__":
    main()
