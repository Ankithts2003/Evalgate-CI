from __future__ import annotations

import json
from typing import Any

import httpx

from evalgate_core.schemas import DatasetCase, JudgeEvaluation, RagResponse, UsageMetadata


class DeterministicJudge:
    name = "lexical"
    version = "v1"

    async def evaluate(self, case: DatasetCase, response: RagResponse) -> JudgeEvaluation:
        from evalgate_core.metrics import compute_metrics

        metrics = compute_metrics(case, response)
        fact_score = metrics["answer_fact_coverage"]
        overlap = metrics["answer_overlap"]
        support = metrics["context_support"]
        relevance = metrics["query_relevance"]
        correctness = 0.45 * fact_score + 0.25 * overlap + 0.20 * support + 0.10 * relevance
        score = max(0.0, min(1.0, correctness))
        rationale = (
            f"Deterministic lexical judge: fact_coverage={fact_score:.2f}, "
            f"answer_overlap={overlap:.2f}, context_support={support:.2f}."
        )
        rubric = {criterion.id: score for criterion in case.rubric}
        return JudgeEvaluation(
            correctness=score,
            faithfulness=support,
            relevance=relevance,
            rationale=rationale,
            judge_name=self.name,
            judge_version=self.version,
            rubric=rubric,
            rubric_score=score if case.rubric else None,
        )


class OpenAICompatibleJudge:
    name = "openai-compatible"

    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        model: str,
        temperature: float = 0.0,
        samples: int = 1,
        timeout_seconds: float = 60.0,
        input_price_per_1m: float = 0.0,
        output_price_per_1m: float = 0.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.temperature = temperature
        self.samples = max(1, samples)
        self.timeout_seconds = timeout_seconds
        self.input_price_per_1m = input_price_per_1m
        self.output_price_per_1m = output_price_per_1m
        self.transport = transport
        self.version = f"{model}@temp{temperature}"
        if self.samples > 1:
            self.version = f"{self.version}x{self.samples}"

    def _prompt(self, case: DatasetCase, response: RagResponse) -> str:
        contexts = "\n".join(f"- {ctx.id}: {ctx.text}" for ctx in response.contexts)
        facts = "\n".join(f"- {fact}" for fact in case.expected_facts) or "(none)"
        rubric_section = ""
        rubric_schema = ""
        if case.rubric:
            criteria = "\n".join(
                f"- {criterion.id}: {criterion.description} (weight={criterion.weight})"
                for criterion in case.rubric
            )
            rubric_section = f"""
Rubric criteria:
{criteria}
"""
            rubric_schema = ', "rubric": {"<criterion_id>": 0.0}, "rubric_score": 0.0'
        return f"""Evaluate this RAG response for regression testing.

Question:
{case.question}

Expected answer:
{case.expected_answer or '(not provided)'}

Expected facts:
{facts}
{rubric_section}
Retrieved contexts:
{contexts or '(none)'}

Candidate answer:
{response.answer or '(empty)'}

Return JSON only with numeric scores from 0 to 1:
{{"correctness": 0.0, "faithfulness": 0.0, "relevance": 0.0, "rationale": "short explanation"{rubric_schema}}}

Definitions:
- correctness: semantic correctness against expected answer/facts.
- faithfulness: whether the answer is supported by retrieved contexts.
- relevance: whether the answer addresses the user's question.
- rubric: optional per-criterion scores keyed by criterion id.
- rubric_score: optional weighted aggregate rubric score."""

    async def evaluate(self, case: DatasetCase, response: RagResponse) -> JudgeEvaluation:
        if self.samples == 1:
            return await self._evaluate_once(case, response)
        samples = [await self._evaluate_once(case, response) for _ in range(self.samples)]
        return _average_samples(samples)

    async def _evaluate_once(self, case: DatasetCase, response: RagResponse) -> JudgeEvaluation:
        payload = {
            "model": self.model,
            "temperature": self.temperature,
            "messages": [
                {"role": "system", "content": "You are a strict RAG evaluation judge. Return valid JSON only."},
                {"role": "user", "content": self._prompt(case, response)},
            ],
        }
        headers = {"Authorization": f"Bearer {self.api_key}"}
        async with httpx.AsyncClient(
            base_url=self.base_url,
            timeout=self.timeout_seconds,
            transport=self.transport,
        ) as client:
            http_response = await client.post("/chat/completions", json=payload, headers=headers)
            http_response.raise_for_status()
            body = http_response.json()
        content = body["choices"][0]["message"]["content"]
        parsed = _extract_json(content)
        rubric, rubric_score = _rubric_result(case, parsed)
        return JudgeEvaluation(
            correctness=_score(parsed.get("correctness")),
            faithfulness=_score(parsed.get("faithfulness")),
            relevance=_score(parsed.get("relevance")),
            rationale=str(parsed.get("rationale", ""))[:1000],
            judge_name=self.name,
            judge_version=self.version,
            rubric=rubric,
            rubric_score=rubric_score,
            usage=_usage_from_body(
                body,
                input_price_per_1m=self.input_price_per_1m,
                output_price_per_1m=self.output_price_per_1m,
            ),
            raw={"model_response": body},
        )


def _average_samples(samples: list[JudgeEvaluation]) -> JudgeEvaluation:
    count = len(samples)
    rubric_keys = {key for sample in samples for key in sample.rubric}
    rubric = {
        key: sum(sample.rubric.get(key, 0.0) for sample in samples) / count
        for key in sorted(rubric_keys)
    }
    rubric_scores = [sample.rubric_score for sample in samples if sample.rubric_score is not None]
    return JudgeEvaluation(
        correctness=sum(sample.correctness for sample in samples) / count,
        faithfulness=sum(sample.faithfulness for sample in samples) / count,
        relevance=sum(sample.relevance for sample in samples) / count,
        rationale=samples[0].rationale,
        judge_name=samples[0].judge_name,
        judge_version=samples[0].judge_version,
        rubric=rubric,
        rubric_score=(sum(rubric_scores) / len(rubric_scores)) if rubric_scores else None,
        usage=_sum_usage([sample.usage for sample in samples]),
        raw={"samples": count},
    )


def _sum_usage(usages: list[UsageMetadata | None]) -> UsageMetadata | None:
    present = [usage for usage in usages if usage is not None]
    if not present:
        return None
    prompt = sum(usage.prompt_tokens or 0 for usage in present)
    completion = sum(usage.completion_tokens or 0 for usage in present)
    total = sum(usage.total_tokens or 0 for usage in present)
    costs = [usage.cost_usd for usage in present if usage.cost_usd is not None]
    return UsageMetadata(
        prompt_tokens=prompt,
        completion_tokens=completion,
        total_tokens=total,
        cost_usd=sum(costs) if costs else None,
    )


def _score(value: Any) -> float:
    try:
        return max(0.0, min(1.0, float(value)))
    except (TypeError, ValueError):
        return 0.0


def _usage_from_body(
    body: dict[str, Any],
    *,
    input_price_per_1m: float,
    output_price_per_1m: float,
) -> UsageMetadata | None:
    usage = body.get("usage")
    if not isinstance(usage, dict):
        return None
    prompt_tokens = usage.get("prompt_tokens")
    completion_tokens = usage.get("completion_tokens")
    total_tokens = usage.get("total_tokens")
    if total_tokens is None and prompt_tokens is not None and completion_tokens is not None:
        total_tokens = int(prompt_tokens) + int(completion_tokens)
    cost_usd = None
    if input_price_per_1m or output_price_per_1m:
        prompt = float(prompt_tokens or 0)
        completion = float(completion_tokens or 0)
        cost_usd = (prompt * input_price_per_1m + completion * output_price_per_1m) / 1_000_000
    return UsageMetadata(
        prompt_tokens=int(prompt_tokens) if prompt_tokens is not None else None,
        completion_tokens=int(completion_tokens) if completion_tokens is not None else None,
        total_tokens=int(total_tokens) if total_tokens is not None else None,
        cost_usd=cost_usd,
        metadata={"model": body.get("model")},
    )


def _rubric_result(case: DatasetCase, parsed: dict[str, Any]) -> tuple[dict[str, float], float | None]:
    if not case.rubric:
        return {}, None
    criterion_ids = {criterion.id for criterion in case.rubric}
    raw_rubric = parsed.get("rubric")
    rubric: dict[str, float] = {}
    if isinstance(raw_rubric, dict):
        for key, value in raw_rubric.items():
            if key in criterion_ids:
                rubric[key] = _score(value)
    rubric_score = parsed.get("rubric_score")
    if rubric_score is None and rubric:
        weighted = 0.0
        weight_total = 0.0
        for criterion in case.rubric:
            weighted += rubric.get(criterion.id, 0.0) * criterion.weight
            weight_total += criterion.weight
        rubric_score = weighted / weight_total if weight_total else None
    score = _score(rubric_score) if rubric_score is not None else None
    return rubric, score


def _extract_json(content: str) -> dict[str, Any]:
    text = content.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.lower().startswith("json"):
            text = text[4:].strip()
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass
    start = text.find("{")
    end = text.rfind("}")
    if start >= 0 and end > start:
        try:
            parsed = json.loads(text[start : end + 1])
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            return {}
    return {}
