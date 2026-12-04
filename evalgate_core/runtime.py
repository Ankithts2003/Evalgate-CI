from __future__ import annotations

import os

import httpx

from evalgate_core.config import Settings
from evalgate_core.judge import CachedJudge, InMemoryJudgeCache, JudgeCache, JudgeProvider
from evalgate_core.openai_judge import DeterministicJudge, OpenAICompatibleJudge
from evalgate_core.rag_client import RagClient
from evalgate_core.runner import EvaluationRunner


def judge_api_key(settings: Settings) -> str | None:
    return settings.judge_api_key or os.environ.get("OPENAI_API_KEY")


def create_judge(settings: Settings, *, mode: str | None = None) -> JudgeProvider:
    selected = (mode or settings.judge_mode).lower()
    if selected in {"deterministic", "lexical", "local"}:
        return DeterministicJudge()
    if selected in {"openai", "llm", "judge"}:
        api_key = judge_api_key(settings)
        if not api_key:
            raise ValueError("judge mode requires EVALGATE_JUDGE_API_KEY or OPENAI_API_KEY")
        return OpenAICompatibleJudge(
            base_url=settings.judge_base_url,
            api_key=api_key,
            model=settings.judge_model,
            temperature=settings.judge_temperature,
            samples=settings.judge_samples,
            timeout_seconds=settings.judge_timeout_seconds,
            input_price_per_1m=settings.judge_input_price_per_1m,
            output_price_per_1m=settings.judge_output_price_per_1m,
        )
    raise ValueError(f"unsupported judge mode: {selected}")


def create_cache(settings: Settings) -> JudgeCache:
    if settings.redis_url:
        from evalgate_core.redis_cache import RedisJudgeCache

        return RedisJudgeCache(settings.redis_url)
    return InMemoryJudgeCache()


def create_judge_with_cache(settings: Settings, *, mode: str | None = None) -> JudgeProvider:
    judge = create_judge(settings, mode=mode)
    return CachedJudge(judge, create_cache(settings), settings.judge_cache_ttl_seconds)


def create_rag_client(
    settings: Settings,
    *,
    target_url: str | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> RagClient:
    return RagClient(
        base_url=target_url or settings.rag_target_url,
        query_path=settings.rag_query_path,
        timeout_seconds=settings.request_timeout_seconds,
        transport=transport,
        input_price_per_1m=settings.rag_input_price_per_1m,
        output_price_per_1m=settings.rag_output_price_per_1m,
    )


def create_runner(
    settings: Settings,
    *,
    target_url: str | None = None,
    judge_mode: str | None = None,
    concurrency: int | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> EvaluationRunner:
    client = create_rag_client(settings, target_url=target_url, transport=transport)
    judge = create_judge_with_cache(settings, mode=judge_mode)
    return EvaluationRunner(
        client=client,
        judge=judge,
        concurrency=concurrency or settings.concurrency,
    )
