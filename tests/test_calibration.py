from evalgate_core.calibration import CalibrationDataset, calibrate, model_family


def test_calibrate_reports_agreement() -> None:
    dataset = CalibrationDataset(
        name="calibration",
        judge_name="lexical",
        judge_version="v1",
        labels=[
            {
                "id": "good",
                "human_scores": {"correctness": 1.0, "faithfulness": 1.0},
                "judge_scores": {"correctness": 0.9, "faithfulness": 1.0},
                "human_verdict": True,
                "judge_verdict": True,
            },
            {
                "id": "bad",
                "human_scores": {"correctness": 0.0, "faithfulness": 0.0},
                "judge_scores": {"correctness": 0.2, "faithfulness": 0.1},
                "human_verdict": False,
                "judge_verdict": False,
            },
        ],
    )

    report = calibrate(dataset)

    assert report.n_labels == 2
    correctness = next(item for item in report.score_agreements if item.metric == "correctness")
    assert correctness.mae == 0.15
    assert correctness.within_tolerance == 0.5
    assert report.verdict_agreement is not None
    assert report.verdict_agreement.accuracy == 1.0
    assert report.verdict_agreement.cohens_kappa == 1.0
    assert any("Fewer than 50 labels" in note for note in report.notes)


def test_same_family_judge_adds_a_bias_note() -> None:
    assert model_family("gpt-4o-mini") == "gpt"
    assert model_family("claude-3-5-sonnet") == "claude"

    report = calibrate(
        CalibrationDataset(
            judge_name="openai-compatible",
            judge_version="gpt-4o-mini@temp0.7",
            judge_model="gpt-4o-mini",
            target_model="gpt-4.1",
            temperature=0.7,
            samples_per_label=1,
            labels=[
                {
                    "id": "only",
                    "human_scores": {"correctness": 1.0},
                    "judge_scores": {"correctness": 1.0},
                    "human_verdict": True,
                    "judge_verdict": True,
                }
            ],
        )
    )

    text = " ".join(report.notes)
    assert "share the gpt model family" in text
    assert "temperature is above 0" in text
