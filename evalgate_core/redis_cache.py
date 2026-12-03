from __future__ import annotations

try:  # pragma: no cover - exercised when Redis is configured
    import redis.asyncio as redis
except ImportError:  # pragma: no cover
    redis = None

from evalgate_core.schemas import JudgeEvaluation


class RedisJudgeCache:
    def __init__(self, redis_url: str, *, prefix: str = "evalgate:judge:"):
        if redis is None:
            raise RuntimeError("redis package is required for RedisJudgeCache")
        self.client = redis.Redis.from_url(redis_url, decode_responses=True)
        self.prefix = prefix

    async def get(self, key: str) -> JudgeEvaluation | None:
        raw = await self.client.get(self.prefix + key)
        if raw is None:
            return None
        return JudgeEvaluation.model_validate_json(raw)

    async def set(self, key: str, value: JudgeEvaluation, ttl_seconds: int) -> None:
        await self.client.set(self.prefix + key, value.model_dump_json(), ex=max(1, ttl_seconds))

    async def aclose(self) -> None:
        await self.client.aclose()
