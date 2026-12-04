from __future__ import annotations

import json
import math
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml
from pydantic import Field

from evalgate_core.schemas import StrictModel


class CalibrationLabel(StrictModel):
    id: str = "label"
    question: str = ""
    answer: str = ""
    human_scores: dict[str, float] = Field(default_factory=dict)
    judge_scores: dict[str, float] = Field(default_factory=dict)
    human_verdict: bool | None = None
    judge_verdict: bool | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class CalibrationDataset(StrictModel):
    name: str = "judge-calibration"
    version: str = "1"
    judge_name: str = "unknown"
    judge_version: str = "unknown"
    judge_model: str | None = None
    target_model: str | None = None
    temperature: float | None = None
    samples_per_label: int = 1
    notes: list[str] = Field(default_factory=list)
    labels: list[CalibrationLabel]


class MetricAgreement(StrictModel):
    metric: str
    n: int
    mae: float
    rmse: float
    within_tolerance: float
    rounded_agreement: float
    pearson: float | None = None
    spearman: float | None = None
    mean_human: float
    mean_judge: float


class VerdictAgreement(StrictModel):
    n: int
    accuracy: float
    cohens_kappa: float | None = None
    true_positives: int = 0
    false_positives: int = 0
    true_negatives: int = 0
    false_negatives: int = 0


class CalibrationDisagreement(StrictModel):
    id: str
    question: str
    human_verdict: bool
    judge_verdict: bool
    human_correctness: float | None = None
    judge_correctness: float | None = None


class CalibrationReport(StrictModel):
    dataset_name: str
    dataset_version: str
    judge_name: str
    judge_version: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    n_labels: int
    score_agreements: list[MetricAgreement] = Field(default_factory=list)
    verdict_agreement: VerdictAgreement | None = None
    disagreements: list[CalibrationDisagreement] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


def load_calibration(source: str | Path) -> CalibrationDataset:
    path = Path(source)
    suffix = path.suffix.lower()
    if suffix in {".yaml", ".yml"}:
        payload = yaml.safe_load(path.read_text(encoding="utf-8"))
    elif suffix == ".json":
        payload = json.loads(path.read_text(encoding="utf-8"))
    else:
        raise ValueError(f"unsupported calibration format: {suffix or '<none>'}")
    if isinstance(payload, list):
        return CalibrationDataset(labels=[CalibrationLabel.model_validate(item) for item in payload])
    return CalibrationDataset.model_validate(payload)


def _mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def _rank(values: list[float]) -> list[float]:
    ordered = sorted((value, index) for index, value in enumerate(values))
    ranks = [0.0] * len(values)
    position = 0
    while position < len(ordered):
        end = position
        while end + 1 < len(ordered) and ordered[end + 1][0] == ordered[position][0]:
            end += 1
        rank = (position + end) / 2 + 1
        for _, index in ordered[position : end + 1]:
            ranks[index] = rank
        position = end + 1
    return ranks


def _pearson(xs: list[float], ys: list[float]) -> float | None:
    if len(xs) < 2:
        return None
    mean_x = _mean(xs)
    mean_y = _mean(ys)
    numerator = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys, strict=True))
    denom_x = math.sqrt(sum((x - mean_x) ** 2 for x in xs))
    denom_y = math.sqrt(sum((y - mean_y) ** 2 for y in ys))
    if denom_x == 0 or denom_y == 0:
        return None
    return numerator / (denom_x * denom_y)


def _spearman(xs: list[float], ys: list[float]) -> float | None:
    if len(xs) < 2:
        return None
    return _pearson(_rank(xs), _rank(ys))


def _cohens_kappa(pairs: list[tuple[bool, bool]]) -> float | None:
    if not pairs:
        return None
    n = len(pairs)
    observed = sum(1 for human, judge in pairs if human == judge) / n
    human_positive = sum(1 for human, _ in pairs if human) / n
    judge_positive = sum(1 for _, judge in pairs if judge) / n
    expected = human_positive * judge_positive + (1 - human_positive) * (1 - judge_positive)
    if expected == 1:
        return None
    return (observed - expected) / (1 - expected)


def _score_agreement(metric: str, pairs: list[tuple[float, float]]) -> MetricAgreement:
    humans = [human for human, _ in pairs]
    judges = [judge for _, judge in pairs]
    errors = [abs(human - judge) for human, judge in pairs]
    return MetricAgreement(
        metric=metric,
        n=len(pairs),
        mae=_mean(errors),
        rmse=math.sqrt(_mean([error * error for error in errors])),
        within_tolerance=sum(1 for error in errors if error <= 0.1) / len(errors),
        rounded_agreement=sum(1 for human, judge in pairs if round(human, 1) == round(judge, 1))
        / len(pairs),
        pearson=_pearson(humans, judges),
        spearman=_spearman(humans, judges),
        mean_human=_mean(humans),
        mean_judge=_mean(judges),
    )


def _verdict_agreement(pairs: list[tuple[bool, bool]]) -> VerdictAgreement:
    tp = sum(1 for human, judge in pairs if human and judge)
    fp = sum(1 for human, judge in pairs if not human and judge)
    tn = sum(1 for human, judge in pairs if not human and not judge)
    fn = sum(1 for human, judge in pairs if human and not judge)
    accuracy = (tp + tn) / len(pairs) if pairs else 0.0
    return VerdictAgreement(
        n=len(pairs),
        accuracy=accuracy,
        cohens_kappa=_cohens_kappa(pairs),
        true_positives=tp,
        false_positives=fp,
        true_negatives=tn,
        false_negatives=fn,
    )


def model_family(name: str | None) -> str | None:
    if not name:
        return None
    lowered = name.lower()
    for needle, family in (
        ("gpt", "gpt"),
        ("openai", "gpt"),
        ("claude", "claude"),
        ("anthropic", "claude"),
        ("gemini", "gemini"),
        ("llama", "llama"),
        ("mistral", "mistral"),
        ("qwen", "qwen"),
    ):
        if needle in lowered:
            return family
    return None


def calibrate(dataset: CalibrationDataset) -> CalibrationReport:
    score_metrics = sorted(
        {
            metric
            for label in dataset.labels
            for metric in set(label.human_scores) | set(label.judge_scores)
        }
    )
    agreements: list[MetricAgreement] = []
    for metric in score_metrics:
        pairs = [
            (label.human_scores[metric], label.judge_scores[metric])
            for label in dataset.labels
            if metric in label.human_scores and metric in label.judge_scores
        ]
        if pairs:
            agreements.append(_score_agreement(metric, pairs))

    verdict_pairs = [
        (label.human_verdict, label.judge_verdict)
        for label in dataset.labels
        if label.human_verdict is not None and label.judge_verdict is not None
    ]
    verdict_pairs = [(human, judge) for human, judge in verdict_pairs if human is not None and judge is not None]

    disagreements = [
        CalibrationDisagreement(
            id=label.id,
            question=label.question,
            human_verdict=bool(human),
            judge_verdict=bool(judge),
            human_correctness=label.human_scores.get("correctness"),
            judge_correctness=label.judge_scores.get("correctness"),
        )
        for label, (human, judge) in zip(
            [
                item
                for item in dataset.labels
                if item.human_verdict is not None and item.judge_verdict is not None
            ],
            verdict_pairs,
            strict=False,
        )
        if human != judge
    ]
    notes: list[str] = list(dataset.notes)
    if len(dataset.labels) < 50:
        notes.append("Fewer than 50 labels; agreement estimates are still noisy.")
    judge_family = model_family(dataset.judge_model)
    target_family = model_family(dataset.target_model)
    if judge_family and target_family and judge_family == target_family:
        notes.append(
            f"Judge and target share the {judge_family} model family. "
            "Same-family judges tend to prefer their own style, so agreement is an upper bound."
        )
    if (
        dataset.temperature is not None
        and dataset.temperature > 0
        and dataset.samples_per_label < 3
    ):
        notes.append(
            "Judge temperature is above 0 with fewer than 3 samples per label. "
            "Prefer temperature 0, or average multiple samples, before treating agreement as stable."
        )
    if not verdict_pairs:
        notes.append("No human/judge verdict pairs supplied; verdict agreement unavailable.")
    return CalibrationReport(
        dataset_name=dataset.name,
        dataset_version=dataset.version,
        judge_name=dataset.judge_name,
        judge_version=dataset.judge_version,
        n_labels=len(dataset.labels),
        score_agreements=agreements,
        verdict_agreement=_verdict_agreement(verdict_pairs) if verdict_pairs else None,
        disagreements=disagreements,
        notes=notes,
    )


def calibration_to_markdown(report: CalibrationReport) -> str:
    lines = [
        f"# Judge Calibration: {report.dataset_name} v{report.dataset_version}",
        "",
        f"- Judge: `{report.judge_name}` / `{report.judge_version}`",
        f"- Labels: {report.n_labels}",
        "",
        "## Score agreement",
        "",
        "| Metric | N | MAE | RMSE | Within 0.1 | 1dp agreement | Pearson | Spearman | Human mean | Judge mean |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for item in report.score_agreements:
        lines.append(
            f"| {item.metric} | {item.n} | {item.mae:.4f} | {item.rmse:.4f} | "
            f"{item.within_tolerance:.3f} | {item.rounded_agreement:.3f} | "
            f"{_fmt(item.pearson)} | {_fmt(item.spearman)} | {item.mean_human:.4f} | {item.mean_judge:.4f} |"
        )
    if report.verdict_agreement:
        verdict = report.verdict_agreement
        lines.extend(
            [
                "",
                "## Verdict agreement",
                "",
                f"- Accuracy: {verdict.accuracy:.4f}",
                f"- Cohen's kappa: {_fmt(verdict.cohens_kappa)}",
                (
                    f"- Confusion: TP={verdict.true_positives}, FP={verdict.false_positives}, "
                    f"TN={verdict.true_negatives}, FN={verdict.false_negatives}"
                ),
            ]
        )
    if report.notes:
        lines.extend(["", "## Notes", ""])
        lines.extend(f"- {note}" for note in report.notes)
    return "\n".join(lines) + "\n"


def _fmt(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.4f}"
