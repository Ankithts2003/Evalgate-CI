from evalgate_core.metrics import compute_metrics, has_refusal
from evalgate_core.schemas import DatasetCase, RagResponse, RetrievedContext


def test_compute_metrics_rewards_supported_answer() -> None:
    case = DatasetCase(
        id="case-1",
        question="What is the stipend?",
        expected_answer="$500",
        expected_facts=["home office stipend is $500"],
        expected_sources=["remote"],
    )
    response = RagResponse(
        answer="The annual home office stipend is $500.",
        contexts=[
            RetrievedContext(
                id="remote#0",
                text="The annual home office stipend is $500 for approved equipment.",
                source_id="remote",
            )
        ],
        sources=["remote"],
    )

    metrics = compute_metrics(case, response)

    assert metrics["answer_fact_coverage"] == 1.0
    assert metrics["context_fact_recall"] == 1.0
    assert metrics["source_recall"] == 1.0
    assert metrics["context_support"] > 0.8


def test_unanswerable_case_requires_refusal() -> None:
    case = DatasetCase(id="unknown", question="What is the CEO salary?", unanswerable=True)
    good = RagResponse(answer="I don't have enough evidence to answer that.")
    bad = RagResponse(answer="The CEO salary is $1,000,000.")

    assert compute_metrics(case, good)["refusal_correctness"] == 1.0
    assert compute_metrics(case, bad)["refusal_correctness"] == 0.0
    assert has_refusal(good.answer)
