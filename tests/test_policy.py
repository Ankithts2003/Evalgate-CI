import pytest

from evalgate_core.policy import GatePolicy, evaluate_gate
from evalgate_core.schemas import EvaluationResult


def _result(score: float, result_id: str = "candidate") -> EvaluationResult:
    return EvaluationResult(
        result_id=result_id,
        dataset_name="demo",
        dataset_version="1",
        target_url="http://demo",
        aggregate={"answer_fact_coverage": score},
        judge_aggregate={"correctness": score},
    )


def test_gate_fails_on_absolute_threshold() -> None:
    policy = GatePolicy(min_scores={"answer_fact_coverage": 0.8})
    report = evaluate_gate(_result(0.5), policy=policy)

    assert not report.passed
    assert report.failures[0].metric == "answer_fact_coverage"


def test_gate_fails_on_regression() -> None:
    policy = GatePolicy(max_regression={"judge_correctness": 0.05})
    report = evaluate_gate(_result(0.70), baseline=_result(0.90, "baseline"), policy=policy)

    assert not report.passed
    assert report.failures[0].metric == "judge_correctness"
    assert report.failures[0].actual == pytest.approx(0.20)
