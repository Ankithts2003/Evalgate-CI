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
    assert compute_metrics(case, good)["missed_refusal_rate"] == 0.0
    assert compute_metrics(case, bad)["missed_refusal_rate"] == 1.0
    assert "false_refusal_rate" not in compute_metrics(case, bad)
    assert has_refusal(good.answer)


def test_answerable_refusal_is_a_false_refusal() -> None:
    case = DatasetCase(id="known", question="What is the stipend?", expected_facts=["$500"])
    refused = RagResponse(answer="I don't have enough evidence to answer that.")
    answered = RagResponse(answer="The stipend is $500.")

    assert compute_metrics(case, refused)["false_refusal_rate"] == 1.0
    assert compute_metrics(case, answered)["false_refusal_rate"] == 0.0
    assert "missed_refusal_rate" not in compute_metrics(case, answered)


def test_exact_match_and_token_f1() -> None:
    case = DatasetCase(id="exact", question="Q", expected_answer="The stipend is $500")
    exact = RagResponse(answer="the stipend is $500")
    partial = RagResponse(answer="The stipend is $500 for equipment")

    exact_metrics = compute_metrics(case, exact)
    partial_metrics = compute_metrics(case, partial)

    assert exact_metrics["exact_match"] == 1.0
    assert exact_metrics["answer_token_f1"] == 1.0
    assert partial_metrics["exact_match"] == 0.0
    assert partial_metrics["answer_token_f1"] < 1.0


def test_format_valid_json_object() -> None:
    case = DatasetCase(id="json", question="Return JSON", expected_format="json_object")
    good = RagResponse(answer='```json\n{"answer": "ok"}\n```')
    bad = RagResponse(answer='["not", "object"]')

    assert compute_metrics(case, good)["format_valid"] == 1.0
    assert compute_metrics(case, bad)["format_valid"] == 0.0


def test_citation_precision_and_semantic_metadata() -> None:
    case = DatasetCase(id="citations", question="Q", expected_sources=["policy"])
    response = RagResponse(
        answer="Answer",
        sources=["policy", "unrelated"],
        contexts=[RetrievedContext(id="policy#0", text="context", source_id="policy")],
        metadata={"semantic_similarity": 0.87},
    )

    metrics = compute_metrics(case, response)

    assert metrics["citation_precision"] == 0.5
    assert metrics["citation_recall"] == 1.0
    assert metrics["semantic_similarity"] == 0.87
    assert "lexical_similarity" in metrics


def test_token_overlap_is_not_reported_as_semantic_similarity() -> None:
    case = DatasetCase(id="lexical", question="What is the stipend?", expected_answer="The stipend is $500")
    response = RagResponse(answer="The stipend is $500 for equipment")

    metrics = compute_metrics(case, response)

    assert "semantic_similarity" not in metrics
    assert metrics["lexical_similarity"] == metrics["answer_token_f1"]
