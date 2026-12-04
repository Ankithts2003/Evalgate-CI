from __future__ import annotations

import asyncio
import os
import time
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI
from pydantic import BaseModel, Field

from evalgate_core.schemas import QueryRequest, RagResponse
from evalgate_demo.generator import ExtractiveAnswerGenerator
from evalgate_demo.retrieval import Document, DocumentStore
from evalgate_demo.seed import load_seed_documents


class IngestDocument(BaseModel):
    id: str = Field(min_length=1)
    text: str = Field(min_length=1)
    metadata: dict[str, Any] = Field(default_factory=dict)


class IngestRequest(BaseModel):
    documents: list[IngestDocument]


class IngestResponse(BaseModel):
    indexed_chunks: int
    document_count: int


def create_app() -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        store = DocumentStore()
        store.ingest(load_seed_documents())
        app.state.store = store
        app.state.small_store = None
        app.state.generator = ExtractiveAnswerGenerator()
        app.state.lock = asyncio.Lock()
        yield

    app = FastAPI(title="EvalGate Demo RAG", version="0.1.0", lifespan=lifespan)

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok", "service": "demo-rag"}

    @app.post("/ingest", response_model=IngestResponse)
    async def ingest(request: IngestRequest) -> IngestResponse:
        async with app.state.lock:
            documents = [Document(id=item.id, text=item.text, metadata=item.metadata) for item in request.documents]
            indexed_chunks = app.state.store.ingest(documents)
            return IngestResponse(
                indexed_chunks=indexed_chunks,
                document_count=len(app.state.store.documents),
            )

    @app.post("/query", response_model=RagResponse)
    async def query(request: QueryRequest) -> RagResponse:
        started = time.perf_counter()
        degrade = str(request.metadata.get("degrade") or os.environ.get("EVALGATE_DEMO_DEGRADE") or "")
        store = app.state.store
        if degrade == "small-chunks":
            if app.state.small_store is None:
                small = DocumentStore()
                small.ingest(load_seed_documents(), max_chars=180)
                app.state.small_store = small
            store = app.state.small_store
        if degrade == "top-k-1":
            top_k = 1
        elif degrade == "top-k-3":
            top_k = min(request.top_k, 3)
        else:
            top_k = request.top_k
        contexts = store.search(request.question, top_k=top_k, rerank=degrade != "no-rerank")
        if degrade == "weak-retriever":
            contexts = []
        answer, model_version, prompt_version = app.state.generator.generate(
            question=request.question,
            contexts=contexts,
            model_version=request.model_version,
            prompt_version=request.prompt_version,
        )
        if degrade == "weak-prompt":
            answer = "Please refer to the employee handbook for details."
            prompt_version = "weak-prompt-v1"
        latency_ms = (time.perf_counter() - started) * 1000
        sources = sorted(
            {
                context.source_id or context.id.split("#", 1)[0]
                for context in contexts
                if context.source_id or "#" in context.id
            }
        )
        return RagResponse(
            answer=answer,
            contexts=contexts,
            sources=sources,
            model_version=model_version,
            prompt_version=prompt_version,
            latency_ms=latency_ms,
            metadata={
                "retriever": "bm25",
                "top_k": top_k,
                "rerank": degrade != "no-rerank",
                "degrade": degrade,
            },
        )

    @app.post("/reset")
    async def reset() -> dict[str, int]:
        async with app.state.lock:
            app.state.store.reset()
            app.state.store.ingest(load_seed_documents())
            return {"documents": len(app.state.store.documents)}

    return app


app = create_app()


def run() -> None:
    import uvicorn

    from evalgate_core.config import get_settings

    settings = get_settings()
    uvicorn.run(
        "evalgate_demo.app:app",
        host=settings.demo_host,
        port=settings.demo_port,
        reload=False,
    )
