"""Record a demo-RAG baseline, a caught regression, and lexical-judge calibration.

Human scores use a rubric that is not the judge formula:
correctness is exact fact-substring coverage, faithfulness is whether answer
sentences appear in the retrieved context, and relevance is question-term overlap.
"""

from __future__ import annotations

import asyncio
import os
from pathlib import Path

import httpx
import yaml

from evalgate_core.calibration import CalibrationDataset, calibrate, calibration_to_markdown
from evalgate_core.dataset import load_dataset
from evalgate_core.metrics import has_refusal, normalize, response_context_text, sentences, tokens
from evalgate_core.openai_judge import DeterministicJudge
from evalgate_core.policy import GatePolicy, evaluate_gate
from evalgate_core.rag_client import RagClient
from evalgate_core.report import result_to_markdown
from evalgate_core.runner import EvaluationRunner
from evalgate_core.schemas import DatasetCase, RagResponse
from evalgate_demo.app import create_app
from evalgate_demo.generator import ExtractiveAnswerGenerator
from evalgate_demo.retrieval import DocumentStore
from evalgate_demo.seed import load_seed_documents

ROOT = Path(__file__).parents[1]


def _demo_app():
    app = create_app()
    store = DocumentStore()
    store.ingest(load_seed_documents())
    app.state.store = store
    app.state.generator = ExtractiveAnswerGenerator()
    return app


async def _run(app, dataset):
    transport = httpx.ASGITransport(app=app)
    async with RagClient(base_url="http://127.0.0.1:8001", transport=transport) as client:
        runner = EvaluationRunner(client=client, judge=DeterministicJudge(), concurrency=8)
        return await runner.run(dataset, target_url="http://127.0.0.1:8001")


def _human(case: DatasetCase, response: RagResponse) -> tuple[dict[str, float], bool]:
    answer = response.answer or ""
    if case.is_unanswerable:
        refused = has_refusal(answer)
        score = 1.0 if refused else 0.0
        return {"correctness": score, "faithfulness": score, "relevance": score}, refused

    facts = case.expected_facts
    if facts:
        correctness = sum(1 for fact in facts if normalize(fact) in normalize(answer)) / len(facts)
    else:
        correctness = 1.0 if answer.strip() else 0.0

    body = answer.split(" Sources:", 1)[0]
    context = response_context_text(response)
    usable = [sentence for sentence in sentences(body) if len(tokens(sentence)) >= 3]
    if not usable:
        faithfulness = 0.0
    else:
        supported = sum(1 for sentence in usable if normalize(sentence) in normalize(context))
        faithfulness = supported / len(usable)

    question_terms = set(tokens(case.question))
    relevance = 1.0 if question_terms and question_terms & set(tokens(answer)) else 0.0
    verdict = correctness == 1.0 and not has_refusal(answer)
    return {
        "correctness": correctness,
        "faithfulness": faithfulness,
        "relevance": relevance,
    }, verdict


def main() -> None:
    dataset = load_dataset(ROOT / "datasets" / "golden" / "golden-qa.yaml")
    app = _demo_app()
    os.environ.pop("EVALGATE_DEMO_DEGRADE", None)
    good = asyncio.run(_run(app, dataset))
    policy = GatePolicy.load(ROOT / "config" / "policy.yaml")
    print("GOOD", {key: round(good.aggregate[key], 4) for key in (
        "answer_fact_coverage",
        "context_fact_recall",
        "refusal_correctness",
        "source_recall",
        "lexical_similarity",
    )})
    print("failed cases", [case.case_id for case in good.failed_cases])

    baseline_path = ROOT / "evals" / "baselines" / "golden-qa.json"
    baseline_path.write_text(good.model_dump_json(indent=2), encoding="utf-8")
    baseline_gate = evaluate_gate(good, baseline=good, policy=policy)
    print("self-gate", baseline_gate.passed, [failure.metric for failure in baseline_gate.failures])

    os.environ["EVALGATE_DEMO_DEGRADE"] = "weak-prompt"
    bad = asyncio.run(_run(app, dataset))
    os.environ.pop("EVALGATE_DEMO_DEGRADE", None)
    bad.gate = evaluate_gate(bad, baseline=good, policy=policy)
    bad.passed = bad.gate.passed
    example_dir = ROOT / "evals" / "examples"
    example_dir.mkdir(parents=True, exist_ok=True)
    (example_dir / "weak-prompt-regression.json").write_text(bad.model_dump_json(indent=2), encoding="utf-8")
    (example_dir / "weak-prompt-regression.md").write_text(result_to_markdown(bad), encoding="utf-8")
    print("BAD gate", bad.passed)
    for failure in bad.gate.failures:
        print(f"  {failure.metric}: {failure.actual:.4f} {failure.expected} baseline={failure.baseline}")

    judge = DeterministicJudge()
    by_id = {case.id: case for case in dataset.cases}
    labels = []
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        for result_case in good.cases:
            case = by_id[result_case.case_id]
            human_scores, human_verdict = _human(case, result_case.response)
            judged = loop.run_until_complete(judge.evaluate(case, result_case.response))
            labels.append(
                {
                    "id": case.id,
                    "question": case.question,
                    "answer": result_case.response.answer,
                    "human_scores": human_scores,
                    "judge_scores": {
                        "correctness": round(judged.correctness, 4),
                        "faithfulness": round(judged.faithfulness, 4),
                        "relevance": round(judged.relevance, 4),
                    },
                    "human_verdict": human_verdict,
                    "judge_verdict": judged.correctness >= 0.8,
                    "metadata": {"source": "demo-rag-live"},
                }
            )
        degraded = 0
        for result_case in good.cases:
            if degraded >= 16 or by_id[result_case.case_id].is_unanswerable:
                continue
            case = by_id[result_case.case_id]
            response = result_case.response.model_copy(
                update={"answer": "Please refer to the employee handbook for details."}
            )
            human_scores, human_verdict = _human(case, response)
            judged = loop.run_until_complete(judge.evaluate(case, response))
            labels.append(
                {
                    "id": f"{case.id}-degraded",
                    "question": case.question,
                    "answer": response.answer,
                    "human_scores": human_scores,
                    "judge_scores": {
                        "correctness": round(judged.correctness, 4),
                        "faithfulness": round(judged.faithfulness, 4),
                        "relevance": round(judged.relevance, 4),
                    },
                    "human_verdict": human_verdict,
                    "judge_verdict": judged.correctness >= 0.8,
                    "metadata": {"source": "degraded-non-answer"},
                }
            )
            degraded += 1
    finally:
        loop.close()

    payload = {
        "name": "demo-rag-lexical-judge",
        "version": "1.0",
        "judge_name": "lexical",
        "judge_version": "v1",
        "judge_model": "lexical",
        "target_model": "demo-rag-extractive",
        "temperature": 0.0,
        "samples_per_label": 1,
        "notes": [
            "Scores are rubric labels on live demo-RAG answers, not copies of the judge.",
            "Correctness is exact fact-substring coverage. Faithfulness is the share of answer sentences found in retrieved context. Relevance is question-term overlap.",
            "Sixteen answerable outputs were replaced with a non-answer so the negative class is real.",
            "Script labels on demo RAG outputs. This is not a human calibration and does not transfer to an LLM judge.",
        ],
        "labels": labels,
    }
    labels_path = ROOT / "datasets" / "calibration" / "demo-rag-script-labels.yaml"
    labels_path.write_text(yaml.safe_dump(payload, sort_keys=False, allow_unicode=True), encoding="utf-8")
    report = calibrate(CalibrationDataset.model_validate(payload))
    report_path = example_dir / "lexical-judge-calibration.json"
    report_path.write_text(report.model_dump_json(indent=2), encoding="utf-8")
    (example_dir / "lexical-judge-calibration.md").write_text(calibration_to_markdown(report), encoding="utf-8")
    print("labels", report.n_labels)
    if report.verdict_agreement:
        print("kappa", report.verdict_agreement.cohens_kappa, "accuracy", report.verdict_agreement.accuracy)
    for item in report.score_agreements:
        print(item.metric, "mae", round(item.mae, 4), "pearson", item.pearson)


if __name__ == "__main__":
    main()
