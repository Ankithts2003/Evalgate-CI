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
    ):
        self.base_url = base_url.rstrip("/")
        self.query_path = query_path if query_path.startswith("/") else f"/{query_path}"
        self.timeout_seconds = timeout_seconds
        self.transport = transport
        self.headers = headers or {}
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
        return RagResponse.model_validate(response.json())

    async def aclose(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        await self.aclose()
