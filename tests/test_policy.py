import pytest

from evalgate_core.policy import GatePolicy, evaluate_gate, gate_blocks_ci
from evalgate_core.schemas import CaseResult, EvaluationResult, JudgeEvaluation


def _judge(score: float) -> JudgeEvaluation:
    return JudgeEvaluation(
        correctness=score,
        faithfulness=score,
        relevance=score,
        rationale="mocked judge",
        judge_name="mock-judge",
        judge_version="test",
    )


def _case(case_id: str, score: float) -> CaseResult:
    return CaseResult(
        case_id=case_id,
        question=case_id,
        metrics={"answer_fact_coverage": score},
        judge=_judge(score),
        passed=True,
    )


def _result(
    score: float,
    result_id: str = "candidate",
    *,
    scores: list[float] | None = None,
    dataset_hash: str | None = None,
    failed: int = 0,
) -> EvaluationResult:
    cases = [_case(f"c{index}", value) for index, value in enumerate(scores or [])]
    for index in range(failed):
        cases.append(
            CaseResult(
                case_id=f"err{index}",
                question=f"err{index}",
                passed=False,
                error="timeout",
            )
        )
    return EvaluationResult(
        result_id=result_id,
        dataset_name="demo",
        dataset_version="1",
        dataset_hash=dataset_hash,
        target_url="http://demo",
        aggregate={"answer_fact_coverage": score},
        judge_aggregate={"correctness": score, "faithfulness": score, "relevance": score},
        cases=cases,
    )


def test_gate_fails_on_absolute_threshold() -> None:
    policy = GatePolicy(min_scores={"answer_fact_coverage": 0.8})
    report = evaluate_gate(_result(0.5), policy=policy)

    assert not report.passed
    assert report.failures[0].metric == "answer_fact_coverage"
    assert report.failures[0].method == "absolute"


def test_gate_fails_on_regression_without_case_scores() -> None:
    policy = GatePolicy(max_regression={"judge_correctness": 0.05})
    report = evaluate_gate(_result(0.70), baseline=_result(0.90, "baseline"), policy=policy)

    assert not report.passed
    assert report.failures[0].metric == "judge_correctness"
    assert report.failures[0].actual == pytest.approx(0.20)
    assert report.failures[0].method == "point"


def test_hard_floor_fails_even_when_regression_allowance_would_pass() -> None:
    policy = GatePolicy(
        hard_floors={"answer_fact_coverage": 0.8},
        max_regression={"answer_fact_coverage": 0.5},
    )
    baseline = _result(0.9, "baseline", scores=[0.9] * 4)
    candidate = _result(0.7, scores=[0.7] * 4)
    report = evaluate_gate(candidate, baseline=baseline, policy=policy)

    assert not report.passed
    assert any(failure.method == "hard_floor" for failure in report.failures)


def test_dataset_hash_mismatch_fails_when_required() -> None:
    policy = GatePolicy(require_same_dataset_hash=True)
    report = evaluate_gate(
        _result(1.0, dataset_hash="sha256:new"),
        baseline=_result(1.0, "baseline", dataset_hash="sha256:old"),
        policy=policy,
    )

    assert not report.passed
    assert report.failures[0].metric == "dataset_hash"


def test_case_errors_fail_the_gate() -> None:
    policy = GatePolicy(fail_on_case_errors=True)
    report = evaluate_gate(_result(1.0, failed=2), policy=policy)

    assert not report.passed
    assert report.failures[0].metric == "case_errors"
    assert report.failures[0].actual == 2


def test_one_case_flip_is_inconclusive() -> None:
    """Seven cases, one total miss. The interval covers the allowance, so this is not a pass."""

    policy = GatePolicy(
        max_regression={"answer_fact_coverage": 0.10, "judge_correctness": 0.10},
        statistics={"enabled": True, "resamples": 1000, "confidence": 0.95, "seed": 0},
    )
    baseline_scores = [1.0] * 7
    candidate_scores = [0.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0]
    report = evaluate_gate(
        _result(sum(candidate_scores) / 7, scores=candidate_scores),
        baseline=_result(1.0, "baseline", scores=baseline_scores),
        policy=policy,
    )

    coverage = next(item for item in report.comparisons if item.metric == "answer_fact_coverage")
    assert coverage.method == "paired_bootstrap"
    assert coverage.n == 7
    assert coverage.drop == pytest.approx(1 / 7)
    assert coverage.ci_low == pytest.approx(0.0)
    assert coverage.ci_high is not None and coverage.ci_high >= coverage.allowance
    assert coverage.verdict == "inconclusive"
    assert coverage.significant is False
    assert report.status == "inconclusive"
    assert report.passed is False
    assert report.on_inconclusive == "warn"
    assert gate_blocks_ci(report) is False
    blocking = evaluate_gate(
        _result(sum(candidate_scores) / 7, scores=candidate_scores),
        baseline=_result(1.0, "baseline", scores=baseline_scores),
        policy=policy.model_copy(update={"on_inconclusive": "fail"}),
    )
    assert blocking.status == "inconclusive"
    assert gate_blocks_ci(blocking) is True
    judge = next(item for item in report.comparisons if item.metric == "judge_correctness")
    assert judge.method == "paired_bootstrap"
    assert judge.verdict == "inconclusive"
    assert judge.significant is False


def test_systematic_drop_fails_paired_bootstrap() -> None:
    policy = GatePolicy(
        max_regression={"judge_correctness": 0.08},
        statistics={"enabled": True, "resamples": 400, "confidence": 0.95, "seed": 1},
    )
    report = evaluate_gate(
        _result(0.80, scores=[0.80] * 40),
        baseline=_result(1.0, "baseline", scores=[1.0] * 40),
        policy=policy,
    )

    assert report.status == "fail"
    assert not report.passed
    failure = report.failures[0]
    assert failure.metric == "judge_correctness"
    assert failure.method == "paired_bootstrap"
    assert failure.actual == pytest.approx(0.20)
    assert failure.ci_low == pytest.approx(0.20)
    assert failure.ci_high == pytest.approx(0.20)


def test_point_estimate_still_fails_a_noisy_flip_when_bootstrap_is_disabled() -> None:
    policy = GatePolicy(
        max_regression={"answer_fact_coverage": 0.10},
        statistics={"enabled": False, "resamples": 100, "confidence": 0.95, "seed": 0},
    )
    candidate_scores = [0.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0]
    report = evaluate_gate(
        _result(sum(candidate_scores) / 7, scores=candidate_scores),
        baseline=_result(1.0, "baseline", scores=[1.0] * 7),
        policy=policy,
    )

    assert not report.passed
    assert report.failures[0].method == "point"
    assert report.failures[0].actual == pytest.approx(1 / 7)


def test_cluster_bootstrap_resamples_documents_not_every_case() -> None:
    policy = GatePolicy(
        max_regression={"answer_fact_coverage": 0.05},
        statistics={"enabled": True, "resamples": 400, "confidence": 0.95, "seed": 2, "clustered": True},
    )
    baseline = _result(1.0, "baseline")
    candidate = _result(0.5)
    baseline.cases = []
    candidate.cases = []
    for index, score in enumerate([1.0, 1.0, 0.0, 0.0]):
        case = _case(f"c{index}", score if index >= 2 else 1.0)
        case.cluster = "remote-work-policy"
        other = _case(f"c{index}", 1.0)
        other.cluster = "remote-work-policy"
        candidate.cases.append(case)
        baseline.cases.append(other)
    report = evaluate_gate(candidate, baseline=baseline, policy=policy)

    comparison = next(item for item in report.comparisons if item.metric == "answer_fact_coverage")
    assert comparison.method == "cluster_bootstrap"
    assert comparison.clusters == 1
    assert comparison.n == 4


def test_case_flips_mark_pass_to_fail() -> None:
    policy = GatePolicy()
    baseline = _result(1.0, "baseline")
    candidate = _result(1.0)
    kept = _case("kept", 1.0)
    dropped = _case("dropped", 1.0)
    dropped.passed = False
    baseline.cases = [_case("kept", 1.0), _case("dropped", 1.0)]
    candidate.cases = [kept, dropped]
    report = evaluate_gate(candidate, baseline=baseline, policy=policy)

    assert len(report.flips) == 1
    assert report.flips[0].case_id == "dropped"
    assert report.flips[0].direction == "regressed"


def test_metric_misses_do_not_count_as_case_errors() -> None:
    policy = GatePolicy(fail_on_case_errors=True)
    result = _result(0.4)
    result.cases = [_case("soft-miss", 0.4)]
    result.cases[0].passed = False
    report = evaluate_gate(result, policy=policy)

    assert report.passed
    assert report.failures == []


def test_mocked_judge_regression_uses_case_scores_not_only_the_aggregate() -> None:
    policy = GatePolicy(max_regression={"judge_correctness": 0.05})
    baseline = _result(0.99, "baseline")
    candidate = _result(0.99)
    baseline.cases = [_case("a", 0.9), _case("b", 0.9)]
    candidate.cases = [_case("a", 0.6), _case("b", 0.6)]
    report = evaluate_gate(candidate, baseline=baseline, policy=policy)

    comparison = next(item for item in report.comparisons if item.metric == "judge_correctness")
    assert comparison.method == "paired_bootstrap"
    assert comparison.drop == pytest.approx(0.30)
    assert comparison.n == 2
    assert comparison.verdict == "fail"
    assert comparison.significant is True
    assert report.status == "fail"
    assert report.failures[0].method == "paired_bootstrap"


def test_drop_whose_interval_sits_under_the_allowance_passes() -> None:
    policy = GatePolicy(
        max_regression={"answer_fact_coverage": 0.10},
        statistics={"enabled": True, "resamples": 200, "confidence": 0.95, "seed": 0},
    )
    report = evaluate_gate(
        _result(0.98, scores=[0.98] * 40),
        baseline=_result(1.0, "baseline", scores=[1.0] * 40),
        policy=policy,
    )

    comparison = report.comparisons[0]
    assert comparison.ci_low == pytest.approx(0.02)
    assert comparison.ci_high == pytest.approx(0.02)
    assert comparison.verdict == "pass"
    assert report.status == "pass"
    assert report.passed
