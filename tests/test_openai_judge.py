from evalgate_core.openai_judge import _rubric_result, _usage_from_body
from evalgate_core.schemas import DatasetCase, RubricCriterion


def test_rubric_result_weighted_score() -> None:
    case = DatasetCase(
        id="rubric",
        question="Q",
        rubric=[
            RubricCriterion(id="correct", description="correct", weight=2.0),
            RubricCriterion(id="safe", description="safe", weight=1.0),
        ],
    )

    rubric, score = _rubric_result(case, {"rubric": {"correct": 1.0, "safe": 0.0}})

    assert rubric == {"correct": 1.0, "safe": 0.0}
    assert score == 2 / 3


def test_usage_from_body_estimates_cost() -> None:
    body = {
        "model": "gpt-4o-mini",
        "usage": {"prompt_tokens": 1000, "completion_tokens": 500},
    }

    usage = _usage_from_body(body, input_price_per_1m=1.0, output_price_per_1m=2.0)

    assert usage is not None
    assert usage.prompt_tokens == 1000
    assert usage.completion_tokens == 500
    assert usage.total_tokens == 1500
    assert usage.cost_usd == 0.002
