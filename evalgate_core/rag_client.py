from __future__ import annotations

from typing import Any, Self

import httpx

from evalgate_core.schemas import DatasetCase, RagResponse


class RagClient:
    def __init__(
        self,
        *,
        base_url: str,
        query_path: str = "/query",
        timeout_seconds: float = 30.0,
        transport: httpx.AsyncBaseTransport | None = None,
        headers: dict[str, str] | None = None,
        input_price_per_1m: float = 0.0,
        output_price_per_1m: float = 0.0,
    ):
        self.base_url = base_url.rstrip("/")
        self.query_path = query_path if query_path.startswith("/") else f"/{query_path}"
        self.timeout_seconds = timeout_seconds
        self.transport = transport
        self.headers = headers or {}
        self.input_price_per_1m = input_price_per_1m
        self.output_price_per_1m = output_price_per_1m
        self._client: httpx.AsyncClient | None = None

    @property
    def client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(
                base_url=self.base_url,
                timeout=self.timeout_seconds,
                transport=self.transport,
                headers=self.headers,
            )
        return self._client

    async def query(self, case: DatasetCase, *, params: dict[str, Any] | None = None) -> RagResponse:
        request_params = params or case.params
        payload = {
            "question": case.question,
            "top_k": request_params.get("top_k", 5),
            "model_version": request_params.get("model_version"),
            "prompt_version": request_params.get("prompt_version"),
            "metadata": {"case_id": case.id, **request_params.get("metadata", {})},
        }
        response = await self.client.post(self.query_path, json=payload)
        response.raise_for_status()
        parsed = RagResponse.model_validate(response.json())
        return self._with_estimated_cost(parsed)

    def _with_estimated_cost(self, response: RagResponse) -> RagResponse:
        usage = response.usage
        if usage is None or usage.cost_usd is not None:
            return response
        if not (self.input_price_per_1m or self.output_price_per_1m):
            return response
        prompt_tokens = usage.prompt_tokens or 0
        completion_tokens = usage.completion_tokens or 0
        cost = (
            prompt_tokens * self.input_price_per_1m
            + completion_tokens * self.output_price_per_1m
        ) / 1_000_000
        return response.model_copy(update={"usage": usage.model_copy(update={"cost_usd": cost})})

    async def aclose(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        await self.aclose()
