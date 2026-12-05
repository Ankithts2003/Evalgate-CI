from __future__ import annotations

import asyncio
import time
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI
from pydantic import BaseModel, Field

from company_rag.generator import CompanyAnswerGenerator
from company_rag.retrieval import CompanyDocumentStore
from company_rag.seed import load_seed_documents
from evalgate_core.schemas import QueryRequest, RagResponse
from evalgate_demo.retrieval import Document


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
        store = CompanyDocumentStore()
        store.ingest(load_seed_documents())
        app.state.store = store
        app.state.generator = CompanyAnswerGenerator()
        app.state.lock = asyncio.Lock()
        yield

    app = FastAPI(
        title="Northstar Company Knowledge RAG",
        version="1.0.0",
        description="Multi-department company KB used as an EvalGate test target.",
        lifespan=lifespan,
    )

    @app.get("/health")
    async def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "service": "company-rag",
            "documents": len(app.state.store.documents),
            "company": "Northstar Technologies",
        }

    @app.get("/departments")
    async def departments() -> dict[str, list[str]]:
        values = sorted(
            {
                str(doc.metadata.get("department") or doc.metadata.get("owner") or "unknown")
                for doc in app.state.store.documents.values()
            }
        )
        return {"departments": values}

    @app.post("/ingest", response_model=IngestResponse)
    async def ingest(request: IngestRequest) -> IngestResponse:
        async with app.state.lock:
            documents = [
                Document(id=item.id, text=item.text, metadata=item.metadata) for item in request.documents
            ]
            indexed_chunks = app.state.store.ingest(documents)
            return IngestResponse(
                indexed_chunks=indexed_chunks,
                document_count=len(app.state.store.documents),
            )

    @app.post("/query", response_model=RagResponse)
    async def query(request: QueryRequest) -> RagResponse:
        started = time.perf_counter()
        department = request.metadata.get("department")
        top_k = request.top_k
        contexts = app.state.store.search(
            request.question,
            top_k=top_k,
            department=str(department) if department else None,
            rerank=True,
        )
        answer, model_version, prompt_version = app.state.generator.generate(
            question=request.question,
            contexts=contexts,
            model_version=request.model_version,
            prompt_version=request.prompt_version,
        )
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
                "retriever": "bm25-department-boost",
                "top_k": top_k,
                "department_filter": department,
                "company": "Northstar Technologies",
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

    uvicorn.run("company_rag.app:app", host="127.0.0.1", port=8002, reload=False)


if __name__ == "__main__":
    run()
