"""A/A the regression gate on a stochastic generator.

The retriever is the bundled BM25 demo. The answer step is a local Ollama
model at temperature 0.7. Repeats of that same system are gated against the
first repeat, using only the regression allowances. Absolute floors from the
extractive demo are left off, because missing those floors would mean the
language model is weaker than the extractive demo, not that the gate cried wolf.
"""

from __future__ import annotations

import asyncio
import os
import time
from pathlib import Path

import httpx
from fastapi import FastAPI

from evalgate_core.dataset import load_dataset
from evalgate_core.openai_judge import DeterministicJudge
from evalgate_core.policy import GatePolicy, evaluate_gate
from evalgate_core.rag_client import RagClient
from evalgate_core.runner import EvaluationRunner
from evalgate_core.schemas import QueryRequest, RagResponse, RetrievedContext
from evalgate_demo.retrieval import DocumentStore
from evalgate_demo.seed import load_seed_documents

ROOT = Path(__file__).parents[1]
MODEL = os.environ.get("EVALGATE_OLLAMA_MODEL", "llama3.1:latest")
TEMPERATURE = 0.7
REPEATS = int(os.environ.get("EVALGATE_AA_REPEATS", "4"))
GATED = (
    "answer_fact_coverage",
    "context_fact_recall",
    "context_support",
    "refusal_correctness",
    "forbidden_phrase_score",
    "source_recall",
    "judge_correctness",
    "judge_faithfulness",
)


class OllamaGenerator:
    prompt_version = "ollama-context-v1"

    def __init__(self, model: str, temperature: float) -> None:
        self.model = model
        self.temperature = temperature
        self.calls = 0

    def generate(self, *, question: str, contexts: list[RetrievedContext]) -> tuple[str, str, str]:
        documents = "\n\n".join(
            f"[{context.source_id or context.id}]\n{context.text}" for context in contexts
        ) or "(no documents retrieved)"
        self.calls += 1
        print(f"ollama call {self.calls}", flush=True)
        response = httpx.post(
            "http://127.0.0.1:11434/api/chat",
            json={
                "model": self.model,
                "stream": False,
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            "Answer using only the documents. If they do not contain the answer, "
                            "say you do not have enough evidence. Do not invent numbers or policy."
                        ),
                    },
                    {
                        "role": "user",
                        "content": f"Documents:\n{documents}\n\nQuestion: {question}",
                    },
                ],
                "options": {"temperature": self.temperature, "num_predict": 160},
            },
            timeout=180.0,
        )
        response.raise_for_status()
        answer = str(response.json().get("message", {}).get("content") or "").strip()
        if not answer:
            answer = "I don't have enough evidence in the retrieved documents to answer that question."
        return answer, self.model, self.prompt_version


def create_target(generator: OllamaGenerator) -> FastAPI:
    store = DocumentStore()
    store.ingest(load_seed_documents())
    app = FastAPI()

    @app.post("/query", response_model=RagResponse)
    async def query(request: QueryRequest) -> RagResponse:
        started = time.perf_counter()
        contexts = store.search(request.question, top_k=request.top_k, rerank=True)
        answer, model_version, prompt_version = await asyncio.to_thread(
            generator.generate,
            question=request.question,
            contexts=contexts,
        )
        sources = sorted(
            {
                context.source_id or context.id.split("#", 1)[0]
                for context in contexts
                if context.source_id or "#" in context.id
            }
        )
        return RagResponse(
            answer=answer,
            contexts=contexts,
            sources=sources,
            model_version=model_version,
            prompt_version=prompt_version,
            latency_ms=(time.perf_counter() - started) * 1000,
            metadata={"retriever": "bm25", "top_k": request.top_k, "generator": generator.model, "temperature": generator.temperature},
        )

    return app


async def _run(app: FastAPI, dataset):
    transport = httpx.ASGITransport(app=app)
    async with RagClient(
        base_url="http://127.0.0.1:8001",
        transport=transport,
        timeout_seconds=180.0,
    ) as client:
        runner = EvaluationRunner(client=client, judge=DeterministicJudge(), concurrency=1)
        return await runner.run(dataset, target_url="http://127.0.0.1:11434")


def _regression_policy(policy: GatePolicy) -> GatePolicy:
    return GatePolicy(
        max_regression=dict(policy.max_regression),
        statistics=policy.statistics,
        fail_on_case_errors=True,
    )


async def main() -> None:
    dataset = load_dataset(ROOT / "datasets" / "golden" / "golden-qa.yaml")
    policy = _regression_policy(GatePolicy.load(ROOT / "config" / "policy.yaml"))
    generator = OllamaGenerator(MODEL, TEMPERATURE)
    app = create_target(generator)
    runs = []
    for index in range(REPEATS):
        print(f"repeat {index + 1}/{REPEATS}", flush=True)
        runs.append(await _run(app, dataset))

    reference = runs[0]
    counts = {"pass": 0, "fail": 0, "inconclusive": 0}
    summary = [
        "| Repeat | Gate | Failures | Inconclusive metrics |",
        "| ---: | --- | --- | --- |",
        "| 1 | reference |  |  |",
    ]
    details: list[str] = []
    for index, result in enumerate(runs[1:], start=2):
        gate = evaluate_gate(result, baseline=reference, policy=policy)
        counts[gate.status] += 1
        failed = ", ".join(item.metric for item in gate.failures) or "—"
        unclear = ", ".join(item.metric for item in gate.comparisons if item.verdict == "inconclusive") or "—"
        summary.append(f"| {index} | {gate.status.upper()} | {failed} | {unclear} |")
        rows = ["| Metric | Value | Drop | 95% interval | Verdict |", "| --- | ---: | ---: | --- | --- |"]
        for key in GATED:
            comparison = next((item for item in gate.comparisons if item.metric == key), None)
            if comparison is None:
                continue
            interval = "point" if comparison.ci_low is None else f"{comparison.ci_low:.3f} to {comparison.ci_high:.3f}"
            rows.append(
                f"| {key} | {comparison.candidate:.3f} | {comparison.drop:.3f} | {interval} | {comparison.verdict} |"
            )
        details.extend([f"### Repeat {index}", "", *rows, ""])

    compared = max(len(runs) - 1, 1)
    lines = [
        "# Stochastic A/A",
        "",
        f"Generator: Ollama `{MODEL}` at temperature {TEMPERATURE}.",
        "Retriever: the bundled BM25 demo, top-k 5, rerank on. Same prompt every repeat.",
        f"Dataset: {dataset.name} v{dataset.version}, {len(dataset.cases)} cases.",
        "Gate: regression allowances only. Absolute minimums and hard floors are off, so a miss is sampling noise rather than the language model falling short of the extractive demo.",
        "The reference is repeat 1. Later repeats are the candidate.",
        "",
        *summary,
        "",
        *details,
        "## Rate",
        "",
        f"Compared {compared} repeat(s) with the first.",
        f"Pass: {counts['pass']}. Inconclusive: {counts['inconclusive']}. Fail: {counts['fail']}.",
        f"False-fail rate on this sample: {counts['fail']}/{compared}.",
        "A fail here is a false alarm. An inconclusive verdict is the gate saying it cannot tell, which is not counted as a false fail.",
        "",
    ]
    example = ROOT / "evals" / "examples"
    example.mkdir(parents=True, exist_ok=True)
    text = "\n".join(lines) + "\n"
    (example / "stochastic-aa.md").write_text(text, encoding="utf-8")
    print(text, flush=True)


if __name__ == "__main__":
    asyncio.run(main())
