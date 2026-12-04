
import httpx

from evalgate_core.openai_judge import DeterministicJudge
from evalgate_core.rag_client import RagClient
from evalgate_core.runner import EvaluationRunner
from evalgate_core.schemas import EvaluationDataset
from evalgate_demo.app import create_app
from evalgate_demo.generator import ExtractiveAnswerGenerator
from evalgate_demo.retrieval import DocumentStore
from evalgate_demo.seed import load_seed_documents


def _app_with_state():
    app = create_app()
    store = DocumentStore()
    store.ingest(load_seed_documents())
    app.state.store = store
    app.state.generator = ExtractiveAnswerGenerator()
    return app


async def test_runner_against_demo_rag() -> None:
    app = _app_with_state()
    transport = httpx.ASGITransport(app=app)
    dataset = EvaluationDataset(
        name="smoke",
        version="1",
        cases=[
            {
                "id": "stipend",
                "question": "What is the annual home office stipend?",
                "expected_answer": "$500",
                "expected_facts": ["home office stipend is $500"],
                "expected_sources": ["remote-work-policy"],
            },
            {
                "id": "unknown",
                "question": "What is the CEO's annual salary?",
                "unanswerable": True,
            },
        ],
    )
    async with RagClient(base_url="http://demo.test", transport=transport) as client:
        runner = EvaluationRunner(client=client, judge=DeterministicJudge(), concurrency=2)
        result = await runner.run(dataset, target_url="http://demo.test")

    assert len(result.cases) == 2
    assert all(case.error is None for case in result.cases)
    assert result.aggregate["answer_fact_coverage"] >= 0.5
    assert result.aggregate["refusal_correctness"] == 1.0
    assert result.judge_aggregate["correctness"] > 0
    assert result.dataset_hash is not None
    assert "total_tokens" in result.usage
    assert "total_cost_usd" in result.cost
