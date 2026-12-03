from __future__ import annotations

import hashlib
import json
from typing import Protocol

from evalgate_core.schemas import DatasetCase, JudgeEvaluation, RagResponse


class JudgeProvider(Protocol):
    name: str
    version: str

    async def evaluate(self, case: DatasetCase, response: RagResponse) -> JudgeEvaluation:
        ...


class JudgeCache(Protocol):
    async def get(self, key: str) -> JudgeEvaluation | None:
        ...

    async def set(self, key: str, value: JudgeEvaluation, ttl_seconds: int) -> None:
        ...


def judge_cache_key(case: DatasetCase, response: RagResponse, judge_version: str) -> str:
    payload = {
        "case": case.model_dump(mode="json"),
        "answer": response.answer,
        "contexts": [context.model_dump(mode="json") for context in response.contexts],
        "judge_version": judge_version,
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


class CachedJudge:
    def __init__(self, provider: JudgeProvider, cache: JudgeCache, ttl_seconds: int = 604800):
        self.provider = provider
        self.cache = cache
        self.ttl_seconds = ttl_seconds
        self.name = provider.name
        self.version = provider.version

    async def evaluate(self, case: DatasetCase, response: RagResponse) -> JudgeEvaluation:
        key = judge_cache_key(case, response, self.provider.version)
        cached = await self.cache.get(key)
        if cached is not None:
            return cached
        evaluation = await self.provider.evaluate(case, response)
        await self.cache.set(key, evaluation, self.ttl_seconds)
        return evaluation


class InMemoryJudgeCache:
    def __init__(self) -> None:
        self._values: dict[str, JudgeEvaluation] = {}

    async def get(self, key: str) -> JudgeEvaluation | None:
        return self._values.get(key)

    async def set(self, key: str, value: JudgeEvaluation, ttl_seconds: int) -> None:
        self._values[key] = value
