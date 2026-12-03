from __future__ import annotations

import json
from typing import Any

import httpx

from evalgate_core.schemas import DatasetCase, JudgeEvaluation, RagResponse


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
        rationale = (
            f"Deterministic lexical judge: fact_coverage={fact_score:.2f}, "
            f"answer_overlap={overlap:.2f}, context_support={support:.2f}."
        )
        return JudgeEvaluation(
            correctness=max(0.0, min(1.0, correctness)),
            faithfulness=support,
            relevance=relevance,
            rationale=rationale,
            judge_name=self.name,
            judge_version=self.version,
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
        timeout_seconds: float = 60.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.temperature = temperature
        self.timeout_seconds = timeout_seconds
        self.transport = transport
        self.version = f"{model}@temp{temperature}"

    def _prompt(self, case: DatasetCase, response: RagResponse) -> str:
        contexts = "\n".join(f"- {ctx.id}: {ctx.text}" for ctx in response.contexts)
        facts = "\n".join(f"- {fact}" for fact in case.expected_facts) or "(none)"
        return f"""Evaluate this RAG response for regression testing.

Question:
{case.question}

Expected answer:
{case.expected_answer or '(not provided)'}

Expected facts:
{facts}

Retrieved contexts:
{contexts or '(none)'}

Candidate answer:
{response.answer or '(empty)'}

Return JSON only with numeric scores from 0 to 1:
{{"correctness": 0.0, "faithfulness": 0.0, "relevance": 0.0, "rationale": "short explanation"}}

Definitions:
- correctness: semantic correctness against expected answer/facts.
- faithfulness: whether the answer is supported by retrieved contexts.
- relevance: whether the answer addresses the user's question."""

    async def evaluate(self, case: DatasetCase, response: RagResponse) -> JudgeEvaluation:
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
        return JudgeEvaluation(
            correctness=_score(parsed.get("correctness")),
            faithfulness=_score(parsed.get("faithfulness")),
            relevance=_score(parsed.get("relevance")),
            rationale=str(parsed.get("rationale", ""))[:1000],
            judge_name=self.name,
            judge_version=self.version,
            raw={"model_response": body},
        )


def _score(value: Any) -> float:
    try:
        return max(0.0, min(1.0, float(value)))
    except (TypeError, ValueError):
        return 0.0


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
